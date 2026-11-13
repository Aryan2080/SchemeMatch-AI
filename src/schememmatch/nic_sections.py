"""Official NIC-2008 2-digit division -> alphabetical section (A-U) crosswalk.

Source: NIC-2008 published by CSO, India. Each section letter spans a range
of 2-digit divisions. ASUSE 2025 field `b2i202a` carries the 2-digit NIC
division. This module maps it into the broader section letter for one-hot
encoding in the clustering feature matrix.

Divisions outside the official NIC range or codes carrying zero/NaN in the raw
data are mapped to `UNKNOWN`.
"""
from __future__ import annotations
from typing import Optional

# NIC-2008 Division-to-Section crosswalk (source: CSO NIC-2008 Hierarchy, India):
#   A  Agriculture, forestry and fishing                           01-03
#   B  Mining and quarrying                                        05-09
#   C  Manufacturing                                               10-33
#   D  Electricity, gas, steam and air conditioning supply         35
#   E  Water supply; sewerage, waste management & remediation      36-39
#   F  Construction                                                41-43
#   G  Wholesale and retail trade; repair of motor vehicles        45-47
#   H  Transportation and storage                                  49-53
#   I  Accommodation and food service activities                   55-56
#   J  Information and communication                               58-63
#   K  Financial and insurance activities                          64-66
#   L  Real estate activities                                      68
#   M  Professional, scientific and technical activities           69-75
#   N  Administrative and support service activities               77-82
#   O  Public administration and defence; compulsory social sec.   84
#   P  Education                                                   85
#   Q  Human health and social work activities                     86-88
#   R  Arts, entertainment and recreation                          90-93
#   S  Other service activities                                    94-96
#   T  Activities of households as employers                       97-98
#   U  Activities of extraterritorial organizations and bodies     99

NIC_DIVISION_TO_SECTION: dict[int, str] = {}
for div in range(1, 4):   NIC_DIVISION_TO_SECTION[div] = "A"
for div in range(5, 10):  NIC_DIVISION_TO_SECTION[div] = "B"
for div in range(10, 34): NIC_DIVISION_TO_SECTION[div] = "C"
NIC_DIVISION_TO_SECTION[35] = "D"
for div in range(36, 40): NIC_DIVISION_TO_SECTION[div] = "E"
for div in range(41, 44): NIC_DIVISION_TO_SECTION[div] = "F"
for div in range(45, 48): NIC_DIVISION_TO_SECTION[div] = "G"
for div in range(49, 54): NIC_DIVISION_TO_SECTION[div] = "H"
for div in range(55, 57): NIC_DIVISION_TO_SECTION[div] = "I"
for div in range(58, 64): NIC_DIVISION_TO_SECTION[div] = "J"
for div in range(64, 67): NIC_DIVISION_TO_SECTION[div] = "K"
NIC_DIVISION_TO_SECTION[68] = "L"
for div in range(69, 76): NIC_DIVISION_TO_SECTION[div] = "M"
for div in range(77, 83): NIC_DIVISION_TO_SECTION[div] = "N"
NIC_DIVISION_TO_SECTION[84] = "O"
NIC_DIVISION_TO_SECTION[85] = "P"
for div in range(86, 89): NIC_DIVISION_TO_SECTION[div] = "Q"
for div in range(90, 94): NIC_DIVISION_TO_SECTION[div] = "R"
for div in range(94, 97): NIC_DIVISION_TO_SECTION[div] = "S"
for div in range(97, 99): NIC_DIVISION_TO_SECTION[div] = "T"
NIC_DIVISION_TO_SECTION[99] = "U"

NIC_SECTION_LABEL: dict[str, str] = {
    "A": "Agriculture, forestry and fishing",
    "B": "Mining and quarrying",
    "C": "Manufacturing",
    "D": "Electricity, gas, steam and air conditioning supply",
    "E": "Water supply; sewerage, waste management & remediation",
    "F": "Construction",
    "G": "Wholesale and retail trade; repair of motor vehicles",
    "H": "Transportation and storage",
    "I": "Accommodation and food service activities",
    "J": "Information and communication",
    "K": "Financial and insurance activities",
    "L": "Real estate activities",
    "M": "Professional, scientific and technical activities",
    "N": "Administrative and support service activities",
    "O": "Public administration and defence; compulsory social security",
    "P": "Education",
    "Q": "Human health and social work activities",
    "R": "Arts, entertainment and recreation",
    "S": "Other service activities",
    "T": "Activities of households as employers",
    "U": "Activities of extraterritorial organizations and bodies",
}


def nic_division_to_section(div: Optional[int]) -> str:
    """Map a 2-digit NIC division integer to its section letter.

    Returns ``"UNKNOWN"`` for None/invalid/outside-range inputs.
    """
    if div is None:
        return "UNKNOWN"
    try:
        d = int(div)
    except (TypeError, ValueError):
        return "UNKNOWN"
    return NIC_DIVISION_TO_SECTION.get(d, "UNKNOWN")


__all__ = ["NIC_DIVISION_TO_SECTION", "NIC_SECTION_LABEL",
             "nic_division_to_section"]
