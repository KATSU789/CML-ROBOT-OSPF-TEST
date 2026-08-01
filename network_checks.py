from __future__ import annotations

import os
import re
import tomllib
from pathlib import Path
from typing import Any

from netmiko import ConnectHandler
from netmiko.exceptions import (
    NetmikoAuthenticationException,
    NetmikoBaseException,
    NetmikoTimeoutException,
)
from robot.api import logger
from robot.api.deco import keyword, library


@library(scope="SUITE", auto_keywords=False)
class NetworkChecks:
    """OSPFダイヤモンド構成の固定show取得と合否判定を提供する。

    接続先はローカルTOMLインベントリへ限定する。認証情報は
    ``NW_USER`` / ``NW_PASS`` があればそれを優先し、なければ
    インベントリの値を使う。
    """

    def __init__(self, inventory_path: str = "devices.toml"):
        self.inventory_path = Path(inventory_path).expanduser().resolve()
        self._devices: dict[str, dict[str, Any]] | None = None

    def _load_devices(self) -> dict[str, dict[str, Any]]:
        if self._devices is not None:
            return self._devices

        with self.inventory_path.open("rb") as stream:
            config = tomllib.load(stream)

        defaults = config.get("defaults", {})
        devices: dict[str, dict[str, Any]] = {}
        for row in config.get("devices", []):
            name = str(row.get("name", "")).strip()
            host = str(row.get("host", "")).strip()
            if not name or not host:
                raise ValueError("Each device requires non-empty name and host")
            if name in devices:
                raise ValueError(f"Duplicate device name: {name}")

            username = os.environ.get("NW_USER") or row.get(
                "username", defaults.get("username")
            )
            password = os.environ.get("NW_PASS") or row.get(
                "password", defaults.get("password")
            )
            if not username or not password:
                raise ValueError(f"Missing credentials for device: {name}")

            settings: dict[str, Any] = {
                "device_type": row.get(
                    "device_type", defaults.get("device_type", "cisco_ios")
                ),
                "host": host,
                "username": username,
                "password": password,
                "conn_timeout": 10,
                "auth_timeout": 10,
                "banner_timeout": 10,
            }
            if row.get("port") is not None:
                settings["port"] = int(row["port"])
            if row.get("secret") or defaults.get("secret"):
                settings["secret"] = row.get("secret", defaults.get("secret"))
            devices[name] = settings

        if not devices:
            raise ValueError("Inventory does not contain any [[devices]] entries")

        self._devices = devices
        return devices

    def _run_show(self, device_name: str, command: str) -> str:
        devices = self._load_devices()
        if device_name not in devices:
            allowed = ", ".join(sorted(devices))
            raise ValueError(
                f"Unknown device: {device_name}. Allowed devices: {allowed}"
            )

        try:
            with ConnectHandler(**devices[device_name]) as connection:
                output = connection.send_command(command, read_timeout=20)
        except (
            NetmikoAuthenticationException,
            NetmikoTimeoutException,
            NetmikoBaseException,
        ) as exc:
            raise RuntimeError(
                f"Read-only check failed on allowed device: {device_name}"
            ) from exc

        if not output.strip():
            raise RuntimeError(f"Device returned an empty response: {device_name}")

        logger.info(
            f"device: {device_name}\ncommand: {command}\n\n{output}",
        )
        return output

    @staticmethod
    def _full_neighbor_ids(output: str) -> set[str]:
        neighbors: set[str] = set()
        for line in output.splitlines():
            fields = line.split()
            if len(fields) >= 3 and fields[2].startswith("FULL"):
                neighbors.add(fields[0])
        return neighbors

    @keyword("R1 Interfaces Should Be Up")
    def r1_interfaces_should_be_up(self) -> None:
        """R1の使用中インターフェイスがup/upであることを確認する。"""
        command = "show ip interface brief"
        output = self._run_show("R1", command)
        expected = {"Ethernet0/0", "Ethernet0/1", "Ethernet0/2", "Loopback0"}
        actual: set[str] = set()

        for line in output.splitlines():
            fields = line.split()
            if len(fields) >= 6 and fields[-2:] == ["up", "up"]:
                actual.add(fields[0])

        missing = expected - actual
        if missing:
            raise AssertionError(
                f"R1 {command}: up/upではない対象={sorted(missing)} "
                f"up/up実測={sorted(actual)}"
            )
        logger.info(f"assertion: PASS\nup/up対象={sorted(expected)}")

    @keyword("R1 OSPF Neighbors Should Be Full")
    def r1_ospf_neighbors_should_be_full(self) -> None:
        """R1のR2/R3隣接がFULLであることを確認する。"""
        command = "show ip ospf neighbor"
        output = self._run_show("R1", command)
        expected = {"10.255.0.2", "10.255.0.3"}
        actual = self._full_neighbor_ids(output)
        missing = expected - actual

        if missing:
            raise AssertionError(
                f"R1 {command}: FULLではないNeighbor ID={sorted(missing)} "
                f"FULL実測={sorted(actual)}"
            )
        logger.info(f"assertion: PASS\nFULL Neighbor ID={sorted(expected)}")

    @keyword("R1 Route To R4 Should Use R2")
    def r1_route_to_r4_should_use_r2(self) -> None:
        """R1からR4への主経路がmetric 21、Ethernet0/1であることを確認する。"""
        command = "show ip route 10.255.0.4"
        output = self._run_show("R1", command)
        route_line = re.search(
            r'Known via "ospf 1",[^\r\n]*\bmetric\s+(\d+)\b',
            output,
        )
        outgoing_interface = re.search(
            r"\bvia\s+Ethernet0/1(?:\s|$)",
            output,
            re.MULTILINE,
        )
        mismatches: list[str] = []

        if route_line is None:
            mismatches.append('protocol="ospf 1"とmetric 21を確認できない')
        else:
            actual_metric = int(route_line.group(1))
            if actual_metric != 21:
                mismatches.append(
                    f"metric 21を期待したが実測はmetric {actual_metric}"
                )

        if outgoing_interface is None:
            mismatches.append("Ethernet0/1経由を確認できない")

        if mismatches:
            raise AssertionError(
                f"R1 {command}: 期待した経路情報と不一致={mismatches}"
            )
        logger.info(
            "assertion: PASS\n"
            'protocol=ospf 1, metric=21, outgoing_interface=Ethernet0/1'
        )

    @keyword("R2 OSPF Neighbors Should Be Full")
    def r2_ospf_neighbors_should_be_full(self) -> None:
        """R2のR1/R4隣接がFULLであることを確認する。"""
        command = "show ip ospf neighbor"
        output = self._run_show("R2", command)
        expected = {"10.255.0.1", "10.255.0.4"}
        actual = self._full_neighbor_ids(output)
        missing = expected - actual

        if missing:
            raise AssertionError(
                f"R2 {command}: FULLではないNeighbor ID={sorted(missing)} "
                f"FULL実測={sorted(actual)}"
            )
        logger.info(f"assertion: PASS\nFULL Neighbor ID={sorted(expected)}")
