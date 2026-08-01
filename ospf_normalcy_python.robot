*** Settings ***
Documentation     Part 6: Python Keywordを呼び、Robot FrameworkのHTML証跡を生成する。
Library           network_checks.py    ${INVENTORY}

*** Variables ***
${INVENTORY}      ${CURDIR}/../part05/devices.toml

*** Test Cases ***
R1 使用中インターフェイスが up/up
    R1 Interfaces Should Be Up

R1 OSPF 隣接が 2つとも FULL
    R1 OSPF Neighbors Should Be Full

R1 から R4 への主経路が R2 経由
    R1 Route To R4 Should Use R2

R2 OSPF 隣接が 2つとも FULL
    R2 OSPF Neighbors Should Be Full
