from __future__ import annotations

import os
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import MagicMock, call, patch

from netmiko.exceptions import NetmikoTimeoutException
from network_checks import NetworkChecks


R1_NEIGHBORS = """\
Neighbor ID     Pri   State           Dead Time   Address         Interface
10.255.0.2        1   FULL/DR         00:00:31    10.0.12.2       Ethernet0/1
10.255.0.3        1   FULL/BDR        00:00:32    10.0.13.3       Ethernet0/2
"""

R2_NEIGHBORS = """\
Neighbor ID     Pri   State           Dead Time   Address         Interface
10.255.0.1        1   FULL/BDR        00:00:31    10.0.12.1       Ethernet0/0
10.255.0.4        1   FULL/DR         00:00:32    10.0.24.4       Ethernet0/2
"""

INTERFACES = """\
Interface              IP-Address      OK? Method Status                Protocol
Ethernet0/0            10.0.14.1       YES manual up                    up
Ethernet0/1            10.0.12.1       YES manual up                    up
Ethernet0/2            10.0.13.1       YES manual up                    up
Ethernet0/3            unassigned      YES unset  administratively down down
Loopback0              10.255.0.1      YES manual up                    up
"""

ROUTE = """\
Routing entry for 10.255.0.4/32
  Known via "ospf 1", distance 110, metric 21, type intra area
  * 10.0.12.2, from 10.255.0.4, via Ethernet0/1
"""


class NetworkChecksTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.inventory = Path(self.tempdir.name) / "devices.toml"
        self.inventory.write_text(
            textwrap.dedent(
                """
                [defaults]
                device_type = "cisco_ios"
                username = "inventory-user"
                password = "inventory-pass"

                [[devices]]
                name = "R1"
                host = "192.0.2.1"

                [[devices]]
                name = "R2"
                host = "192.0.2.2"
                """
            ).strip()
            + "\n",
            encoding="utf-8",
        )
        self.library = NetworkChecks(str(self.inventory))

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_all_expected_results_pass(self) -> None:
        outputs = [INTERFACES, R1_NEIGHBORS, ROUTE, R2_NEIGHBORS]
        with patch.object(
            self.library, "_run_show", side_effect=outputs
        ) as run_show:
            self.library.r1_interfaces_should_be_up()
            self.library.r1_ospf_neighbors_should_be_full()
            self.library.r1_route_to_r4_should_use_r2()
            self.library.r2_ospf_neighbors_should_be_full()

        self.assertEqual(
            run_show.call_args_list,
            [
                call("R1", "show ip interface brief"),
                call("R1", "show ip ospf neighbor"),
                call("R1", "show ip route 10.255.0.4"),
                call("R2", "show ip ospf neighbor"),
            ],
        )

    def test_missing_neighbor_has_specific_failure(self) -> None:
        with patch.object(
            self.library,
            "_run_show",
            return_value=R1_NEIGHBORS.splitlines()[0],
        ):
            with self.assertRaisesRegex(
                AssertionError,
                "FULLではないNeighbor ID=.*10.255.0.2.*10.255.0.3",
            ):
                self.library.r1_ospf_neighbors_should_be_full()

    def test_unexpected_route_has_specific_failure(self) -> None:
        with patch.object(
            self.library,
            "_run_show",
            return_value=ROUTE.replace("metric 21", "metric 31"),
        ):
            with self.assertRaisesRegex(AssertionError, "metric 21"):
                self.library.r1_route_to_r4_should_use_r2()

    def test_route_boundaries_do_not_false_pass(self) -> None:
        cases = [
            (
                "metric 210",
                "metric 210",
                ROUTE.replace("metric 21", "metric 210"),
            ),
            (
                "metric 211",
                "metric 211",
                ROUTE.replace("metric 21", "metric 211"),
            ),
            (
                "Ethernet0/10",
                "Ethernet0/1",
                ROUTE.replace("via Ethernet0/1", "via Ethernet0/10"),
            ),
        ]

        for case_name, expected_failure, output in cases:
            with self.subTest(case_name=case_name):
                with patch.object(
                    self.library,
                    "_run_show",
                    return_value=output,
                ):
                    with self.assertRaisesRegex(
                        AssertionError,
                        expected_failure,
                    ):
                        self.library.r1_route_to_r4_should_use_r2()

    def test_environment_credentials_override_inventory(self) -> None:
        with patch.dict(
            os.environ,
            {"NW_USER": "env-user", "NW_PASS": "env-pass"},
            clear=False,
        ):
            devices = NetworkChecks(str(self.inventory))._load_devices()

        self.assertEqual(devices["R1"]["username"], "env-user")
        self.assertEqual(devices["R1"]["password"], "env-pass")

    @patch("network_checks.ConnectHandler")
    def test_unknown_device_is_rejected_before_connection(
        self, connect_handler
    ) -> None:
        with self.assertRaisesRegex(ValueError, "Unknown device"):
            self.library._run_show("R9", "show ip ospf neighbor")
        connect_handler.assert_not_called()

    @patch("network_checks.ConnectHandler")
    def test_empty_output_becomes_keyword_failure(self, connect_handler) -> None:
        connection = MagicMock()
        connection.send_command.return_value = "   "
        connect_handler.return_value.__enter__.return_value = connection

        with self.assertRaisesRegex(RuntimeError, "empty response"):
            self.library._run_show("R1", "show ip ospf neighbor")

    @patch("network_checks.ConnectHandler")
    def test_connection_details_are_hidden_from_failure(
        self, connect_handler
    ) -> None:
        connect_handler.side_effect = NetmikoTimeoutException(
            "sensitive socket details"
        )

        with self.assertRaisesRegex(
            RuntimeError, "Read-only check failed on allowed device: R1"
        ) as captured:
            self.library._run_show("R1", "show ip ospf neighbor")

        self.assertNotIn("sensitive socket details", str(captured.exception))


if __name__ == "__main__":
    unittest.main()
