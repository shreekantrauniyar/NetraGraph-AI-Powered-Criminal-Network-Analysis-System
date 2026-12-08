"""Synthetic dataset generator for NetraGraph (SIH 2026 | PS 26189).

Generates 100% SYNTHETIC Indian law-enforcement, telecom (CDR), financial,
social-media, and criminal-history data with a hidden 15-member drug-trafficking
and hawala money-laundering ring embedded inside a 250-person population.

Run standalone:
    python data/generate_data.py
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_DATA_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "netragraph.db"

# City & cell-tower coordinates focused on Bengaluru / Karnataka + key Indian metros
CITY_TOWERS: Dict[str, List[Tuple[str, float, float]]] = {
    "Bengaluru": [
        ("Indiranagar 100ft Rd", 12.9784, 77.6408),
        ("Shivajinagar Bus Stand", 12.9857, 77.6057),
        ("Yeshwanthpur TTMC", 13.0285, 77.5409),
        ("Chickpet Market Hub", 12.9682, 77.5772),
        ("Koramangala 4th Block", 12.9352, 77.6245),
        ("Whitefield ITPL", 12.9850, 77.7365),
        ("Electronic City Phase 1", 12.8452, 77.6602),
        ("KR Market Flyover", 12.9634, 77.5750),
        ("Majestic Railway Yard", 12.9767, 77.5713),
        ("Yelahanka Old Town", 13.1007, 77.5963),
    ],
    "Mangaluru": [
        ("Mangaluru New Port", 12.9225, 74.8124),
        ("Hampankatta Junction", 12.8705, 74.8427),
        ("Surathkal Highway", 12.9901, 74.7937),
    ],
    "Hubballi": [
        ("Hubballi Old Yard", 15.3526, 75.1372),
        ("Vidyanagar Cross", 15.3688, 75.1213),
    ],
    "Mysuru": [
        ("Mysuru KR Circle", 12.3052, 76.6552),
        ("Hebbal Industrial Area", 12.3568, 76.6122),
    ],
    "Mumbai": [
        ("Andheri West Link Rd", 19.1364, 72.8296),
        ("Fort Ballard Pier", 18.9368, 72.8397),
        ("Kurla Terminus Yard", 19.0691, 72.8855),
    ],
    "Hyderabad": [
        ("Banjara Hills Rd 12", 17.4126, 78.4398),
        ("Begum Bazar Trade Hub", 17.3728, 78.4694),
    ],
    "Chennai": [
        ("Parrys Corner Port", 13.0908, 80.2896),
        ("T Nagar Pondy Bazar", 13.0418, 80.2341),
    ],
    "Pune": [
        ("Shivajinagar Station", 18.5314, 73.8446),
        ("Hinjewadi Phase 2", 18.5913, 73.7389),
    ],
}

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Rohan", "Karthik", "Siddharth", "Nikhil",
    "Pranav", "Varun", "Manoj", "Suresh", "Rajesh", "Anil", "Vinay", "Harish",
    "Gaurav", "Naveen", "Kiran", "Chetan", "Mahesh", "Tariq", "Salman",
    "Faizan", "Bilal", "Ananya", "Priya", "Divya", "Sneha", "Kavya", "Meera",
    "Nandini", "Pooja", "Shruti", "Ritu", "Ayesha", "Zoya", "Sameer", "Dev",
    "Yash", "Tejas", "Abhishek", "Ashwin", "Bharath", "Darshan", "Eshwar",
]

LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Reddy", "Nair", "Gowda", "Rao", "Kulkarni",
    "Deshmukh", "Joshi", "Iyer", "Menon", "Bhat", "Shetty", "Hegde", "Kamath",
    "Gupta", "Agarwal", "Mehta", "Malhotra", "Kapoor", "Choudhary", "Khan",
    "Siddiqui", "Ansari", "Qureshi", "Shaikh", "Das", "Bose", "Mukherjee",
    "Chauhan", "Rathore", "Bansal", "Mittal", "Sinha", "Mishra", "Tiwari",
]

OCCUPATIONS = [
    "Software Engineer", "Textile Merchant", "Logistics Coordinator",
    "Pharmacy Owner", "Transport Contractor", "Import-Export Agent",
    "Chartered Accountant", "Real Estate Broker", "Auto Fleet Operator",
    "Wholesale Grain Dealer", "Hardware Store Owner", "Travel Agent",
    "Freelance Designer", "Warehouse Supervisor", "Forex Clerk",
]

VEHICLE_PREFIXES = {
    "Bengaluru": ["KA-01", "KA-02", "KA-03", "KA-04", "KA-05"],
    "Mangaluru": ["KA-19"],
    "Hubballi": ["KA-25"],
    "Mysuru": ["KA-09"],
    "Mumbai": ["MH-01", "MH-02"],
    "Hyderabad": ["TS-09"],
    "Chennai": ["TN-01"],
    "Pune": ["MH-12"],
}

# Planted 15-member drug-trafficking & hawala syndicate (100% synthetic)
PLANTED_RING = [
    {
        "person_id": "P001",
        "name": "Vikramjit Singh Gill",
        "aliases": "Vicky Bhai;V.S. Gill;Vikram Gill",
        "age": 44,
        "area": "Indiranagar 100ft Rd",
        "city": "Bengaluru",
        "occupation": "Import-Export Agent",
        "role": "Kingpin",
        "vehicle": "KA-03-MX-7007",
    },
    {
        "person_id": "P002",
        "name": "Mohammed Irfan Khan",
        "aliases": "Mohd Irfan;Irfan K.;Irfan Khan",
        "age": 37,
        "area": "Shivajinagar Bus Stand",
        "city": "Bengaluru",
        "occupation": "Transport Contractor",
        "role": "Lieutenant",
        "vehicle": "KA-01-MN-4482",
    },
    {
        "person_id": "P003",
        "name": "Raghavendra Shetty",
        "aliases": "Raghu Shetty;R. Shetty",
        "age": 39,
        "area": "Mangaluru New Port",
        "city": "Mangaluru",
        "occupation": "Shipping Broker",
        "role": "Lieutenant",
        "vehicle": "KA-19-EF-9012",
    },
    {
        "person_id": "P004",
        "name": "Sandeep Kulkarni",
        "aliases": "Sandy K;S. Kulkarni",
        "age": 34,
        "area": "Koramangala 4th Block",
        "city": "Bengaluru",
        "occupation": "Nightclub Promoter",
        "role": "Lieutenant",
        "vehicle": "KA-05-ZK-3319",
    },
    {
        "person_id": "P005",
        "name": "Arjun Gowda",
        "aliases": "Arjun G;A. Gowda",
        "age": 27,
        "area": "Yeshwanthpur TTMC",
        "city": "Bengaluru",
        "occupation": "Fleet Driver",
        "role": "Courier",
        "vehicle": "KA-02-AB-8821",
    },
    {
        "person_id": "P006",
        "name": "Imran Pasha",
        "aliases": "Immu;Imran P.",
        "age": 26,
        "area": "KR Market Flyover",
        "city": "Bengaluru",
        "occupation": "Parcel Rider",
        "role": "Courier",
        "vehicle": "KA-01-TR-5510",
    },
    {
        "person_id": "P007",
        "name": "Karthik Nair",
        "aliases": "K. Nair;Karthik N",
        "age": 29,
        "area": "Hebbal Industrial Area",
        "city": "Mysuru",
        "occupation": "Logistics Runner",
        "role": "Courier",
        "vehicle": "KA-09-PQ-2140",
    },
    {
        "person_id": "P008",
        "name": "Deepak Verma",
        "aliases": "D. Verma;Deepu V",
        "age": 31,
        "area": "Hubballi Old Yard",
        "city": "Hubballi",
        "occupation": "Truck Operator",
        "role": "Courier",
        "vehicle": "KA-25-HG-6044",
    },
    {
        "person_id": "P009",
        "name": "Harshvardhan Parekh",
        "aliases": "H. Parekh;Parekh Forex",
        "age": 46,
        "area": "Fort Ballard Pier",
        "city": "Mumbai",
        "occupation": "Angadia & Forex Trader",
        "role": "Financier",
        "vehicle": "MH-01-DK-9940",
    },
    {
        "person_id": "P010",
        "name": "Nitin Agarwal",
        "aliases": "Nitin A;Agarwal Traders",
        "age": 41,
        "area": "Chickpet Market Hub",
        "city": "Bengaluru",
        "occupation": "Wholesale Bullion Dealer",
        "role": "Financier",
        "vehicle": "KA-01-CP-1198",
    },
    {
        "person_id": "P011",
        "name": "Farhan Siddiqui",
        "aliases": "F. Siddiqui;Farhan S",
        "age": 38,
        "area": "Begum Bazar Trade Hub",
        "city": "Hyderabad",
        "occupation": "Shell Firm Director",
        "role": "Financier",
        "vehicle": "TS-09-FA-4402",
    },
    {
        "person_id": "P012",
        "name": "Ramesh Babu",
        "aliases": "R. Babu",
        "age": 35,
        "area": "Electronic City Phase 1",
        "city": "Bengaluru",
        "occupation": "Godown Caretaker",
        "role": "Peripheral Associate",
        "vehicle": "KA-05-RB-7102",
    },
    {
        "person_id": "P013",
        "name": "Santosh Hegde",
        "aliases": "S. Hegde",
        "age": 42,
        "area": "Hampankatta Junction",
        "city": "Mangaluru",
        "occupation": "Customs Clerk",
        "role": "Peripheral Associate",
        "vehicle": "KA-19-SH-3308",
    },
    {
        "person_id": "P014",
        "name": "Prakash Rao",
        "aliases": "P. Rao",
        "age": 33,
        "area": "Whitefield ITPL",
        "city": "Bengaluru",
        "occupation": "Chemical Supplier",
        "role": "Peripheral Associate",
        "vehicle": "KA-03-PR-6711",
    },
    {
        "person_id": "P015",
        "name": "Zaid Qureshi",
        "aliases": "Zaid Q",
        "age": 30,
        "area": "Andheri West Link Rd",
        "city": "Mumbai",
        "occupation": "Travel Agency Clerk",
        "role": "Peripheral Associate",
        "vehicle": "MH-02-ZQ-8120",
    },
]


def _make_phone(rng: random.Random) -> str:
    prefix = rng.choice(["9845", "9980", "9740", "9611", "9886", "9900", "9820", "9849"])
    return f"+91{prefix}{rng.randint(100000, 999999)}"


def _make_imei(rng: random.Random) -> str:
    return "35" + "".join(str(rng.randint(0, 9)) for _ in range(13))


def _make_vehicle(rng: random.Random, city: str) -> str:
    pref = rng.choice(VEHICLE_PREFIXES.get(city, ["KA-01"]))
    letters = "".join(rng.choices("ABCDEFGHJKLMNPQRSTUVWXYZ", k=2))
    digits = rng.randint(1000, 9999)
    return f"{pref}-{letters}-{digits}"


def generate_persons(rng: random.Random) -> Tuple[List[dict], Dict[str, List[str]], Dict[str, List[str]]]:
    """Create 250 synthetic persons and allocate phones/IMEIs."""
    persons: List[dict] = []
    person_phones: Dict[str, List[str]] = {}
    person_imeis: Dict[str, List[str]] = {}

    used_names = set()
    used_phones = set()

    def unique_phone() -> str:
        while True:
            ph = _make_phone(rng)
            if ph not in used_phones:
                used_phones.add(ph)
                return ph

    # 1. Insert 15 planted ring members
    shared_burner_imei_1 = "358901234567891"  # shared between P002 and P005
    shared_burner_imei_2 = "358901234567892"  # shared between P003 and P007
    shared_burner_imei_3 = "358901234567893"  # shared between P001 and P004

    for idx, member in enumerate(PLANTED_RING):
        pid = member["person_id"]
        used_names.add(member["name"])
        primary_ph = unique_phone()
        # Ring members get 2 to 5 burner SIMs
        num_sims = 5 if member["role"] in ("Kingpin", "Lieutenant") else (4 if member["role"] == "Courier" else 3)
        phones = [primary_ph] + [unique_phone() for _ in range(num_sims - 1)]
        person_phones[pid] = phones

        imeis = [_make_imei(rng)]
        if pid in ("P002", "P005"):
            imeis.append(shared_burner_imei_1)
        elif pid in ("P003", "P007"):
            imeis.append(shared_burner_imei_2)
        elif pid in ("P001", "P004"):
            imeis.append(shared_burner_imei_3)
        person_imeis[pid] = imeis

        handle_slug = member["name"].lower().split()[0] + str(10 + idx)
        acct = f"ACCT900100{1000 + idx}"
        upi = f"{handle_slug}@okicici"

        persons.append(
            {
                "person_id": pid,
                "name": member["name"],
                "aliases": member["aliases"],
                "age": member["age"],
                "area": member["area"],
                "city": member["city"],
                "occupation": member["occupation"],
                "primary_phone": primary_ph,
                "primary_account": acct,
                "upi_id": upi,
                "vehicle_plate": member["vehicle"],
                "is_synthetic": 1,
            }
        )

    # 2. Insert 235 background citizens
    cities = list(CITY_TOWERS.keys())
    city_weights = [0.48, 0.08, 0.06, 0.08, 0.10, 0.08, 0.06, 0.06]
    for i in range(16, 251):
        pid = f"P{i:03d}"
        while True:
            full_name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
            if full_name not in used_names:
                used_names.add(full_name)
                break
        city = rng.choices(cities, weights=city_weights, k=1)[0]
        tower = rng.choice(CITY_TOWERS[city])[0]
        ph = unique_phone()
        person_phones[pid] = [ph]
        person_imeis[pid] = [_make_imei(rng)]
        slug = full_name.lower().replace(" ", ".") + str(i)
        persons.append(
            {
                "person_id": pid,
                "name": full_name,
                "aliases": "",
                "age": rng.randint(21, 64),
                "area": tower,
                "city": city,
                "occupation": rng.choice(OCCUPATIONS),
                "primary_phone": ph,
                "primary_account": f"ACCT500200{2000 + i}",
                "upi_id": f"{slug}@okhdfcbank",
                "vehicle_plate": _make_vehicle(rng, city) if rng.random() < 0.65 else "",
                "is_synthetic": 1,
            }
        )

    return persons, person_phones, person_imeis


def generate_cdr(
    rng: random.Random,
    persons: List[dict],
    person_phones: Dict[str, List[str]],
    person_imeis: Dict[str, List[str]],
) -> List[dict]:
    """Generate ~8,000 CDR rows with planted burner-phone & late-night ring bursts."""
    person_map = {p["person_id"]: p for p in persons}
    base_date = datetime(2026, 8, 1, 0, 0, 0)
    records: List[dict] = []
    call_counter = 1

    # Explicit syndicate communication pairs (Kingpin -> Lieutenants -> Couriers/Financiers -> Peripherals)
    ring_edges = [
        ("P001", "P002"), ("P001", "P003"), ("P001", "P004"),
        ("P001", "P009"), ("P001", "P010"),
        ("P002", "P005"), ("P002", "P006"), ("P002", "P010"), ("P002", "P012"),
        ("P003", "P007"), ("P003", "P008"), ("P003", "P013"), ("P003", "P009"),
        ("P004", "P005"), ("P004", "P006"), ("P004", "P010"), ("P004", "P014"),
        ("P005", "P006"), ("P005", "P012"), ("P006", "P014"),
        ("P007", "P008"), ("P007", "P013"), ("P008", "P012"),
        ("P009", "P010"), ("P009", "P011"), ("P009", "P015"),
        ("P010", "P011"), ("P011", "P015"), ("P011", "P003"),
    ]

    # Burst shipment days (0-89)
    burst_days = [14, 29, 45, 62, 78]

    # 1. Generate ~1,350 ring calls (heavy late-night & burner-IMEI usage)
    for _ in range(1350):
        u, v = rng.choice(ring_edges)
        if rng.random() < 0.5:
            u, v = v, u
        # 65% occur in late-night windows (23:00 to 04:00) or on burst days
        if rng.random() < 0.65:
            day = rng.choice(burst_days) if rng.random() < 0.55 else rng.randint(0, 89)
            hour = rng.choice([23, 0, 1, 2, 3, 4])
        else:
            day = rng.randint(0, 89)
            hour = rng.randint(8, 22)

        ts = base_date + timedelta(
            days=day, hours=hour, minutes=rng.randint(0, 59), seconds=rng.randint(0, 59)
        )
        caller_city = person_map[u]["city"]
        tower_name, t_lat, t_lon = rng.choice(CITY_TOWERS[caller_city])
        # Use burner SIMs frequently
        caller_num = rng.choice(person_phones[u])
        receiver_num = rng.choice(person_phones[v])
        # Choose burner IMEI when available
        imei = person_imeis[u][-1] if rng.random() < 0.72 else person_imeis[u][0]

        records.append(
            {
                "call_id": f"CDR{call_counter:06d}",
                "caller_id": u,
                "caller_number": caller_num,
                "receiver_id": v,
                "receiver_number": receiver_num,
                "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                "duration_sec": rng.randint(18, 210),
                "tower_location": tower_name,
                "tower_city": caller_city,
                "tower_lat": round(t_lat + rng.uniform(-0.005, 0.005), 5),
                "tower_lon": round(t_lon + rng.uniform(-0.005, 0.005), 5),
                "imei": imei,
            }
        )
        call_counter += 1

    # 2. Generate ~6,650 normal citizen calls (with realistic social clusters)
    normal_ids = [f"P{i:03d}" for i in range(16, 251)]
    # Pre-assign 3-6 regular contacts per normal citizen
    contacts = {
        pid: rng.sample([x for x in normal_ids if x != pid], k=rng.randint(3, 6))
        for pid in normal_ids
    }
    # Add a few incidental calls between normal people and ring members (for realism)
    for _ in range(6650):
        u = rng.choice(normal_ids)
        if rng.random() < 0.015:
            # Rare innocent business call to a ring member
            v = rng.choice(["P009", "P010", "P012", "P014", "P015"])
        else:
            v = rng.choice(contacts[u]) if rng.random() < 0.85 else rng.choice(normal_ids)
            if v == u:
                v = contacts[u][0]

        day = rng.randint(0, 89)
        hour = rng.choices(
            list(range(24)),
            weights=[1, 1, 0.5, 0.5, 0.5, 1, 2, 4, 6, 8, 9, 9, 8, 8, 8, 8, 9, 9, 9, 8, 7, 5, 3, 2],
            k=1,
        )[0]
        ts = base_date + timedelta(
            days=day, hours=hour, minutes=rng.randint(0, 59), seconds=rng.randint(0, 59)
        )
        caller_city = person_map[u]["city"]
        tower_name, t_lat, t_lon = rng.choice(CITY_TOWERS[caller_city])
        records.append(
            {
                "call_id": f"CDR{call_counter:06d}",
                "caller_id": u,
                "caller_number": person_phones[u][0],
                "receiver_id": v,
                "receiver_number": person_phones[v][0],
                "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                "duration_sec": rng.randint(15, 620),
                "tower_location": tower_name,
                "tower_city": caller_city,
                "tower_lat": round(t_lat + rng.uniform(-0.008, 0.008), 5),
                "tower_lon": round(t_lon + rng.uniform(-0.008, 0.008), 5),
                "imei": person_imeis[u][0],
            }
        )
        call_counter += 1

    records.sort(key=lambda r: r["timestamp"])
    return records


def generate_transactions(rng: random.Random, persons: List[dict]) -> List[dict]:
    """Generate ~3,000 financial records with structuring, layering, cycles, and pass-through."""
    person_map = {p["person_id"]: p for p in persons}
    base_date = datetime(2026, 8, 1, 9, 0, 0)
    txns: List[dict] = []
    txn_id = 1

    def add_txn(src: str, dst: str, amount: float, ts: datetime, mode: str, remarks: str) -> None:
        nonlocal txn_id
        txns.append(
            {
                "txn_id": f"TXN{txn_id:06d}",
                "from_account": person_map[src]["primary_account"],
                "from_person_id": src,
                "to_account": person_map[dst]["primary_account"],
                "to_person_id": dst,
                "amount": round(amount, 2),
                "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                "mode": mode,
                "remarks": remarks,
            }
        )
        txn_id += 1

    # 1. Structuring / smurfing (many sub-Rs.50,000 transfers just under reporting threshold)
    smurf_sources = ["P005", "P006", "P007", "P008", "P012", "P013", "P014", "P015"]
    for wave in range(12):
        wave_ts = base_date + timedelta(days=wave * 7 + 2)
        target = rng.choice(["P010", "P009", "P011"])
        for k in range(5):
            src = smurf_sources[(wave + k) % len(smurf_sources)]
            amt = rng.uniform(46800, 49850)
            t = wave_ts + timedelta(minutes=rng.randint(15, 220))
            add_txn(src, target, amt, t, rng.choice(["UPI", "IMPS"]), "Trade settlement invoice")

    # 2. Layering chains + Rapid in-out pass-through accounts (P010 -> P011 -> P009 -> P001)
    chains = [
        ["P006", "P010", "P011", "P009", "P001"],
        ["P005", "P010", "P009", "P001"],
        ["P007", "P003", "P011", "P009", "P001"],
        ["P008", "P002", "P010", "P009", "P001"],
    ]
    for rep in range(18):
        chain = chains[rep % len(chains)]
        t_cur = base_date + timedelta(days=rep * 4 + 5, hours=rng.randint(1, 8))
        amt = rng.uniform(145000, 320000)
        for i in range(len(chain) - 1):
            add_txn(
                chain[i],
                chain[i + 1],
                amt,
                t_cur,
                "NEFT" if amt >= 50000 else "IMPS",
                "Bullion / logistics advance",
            )
            amt *= rng.uniform(0.95, 0.985)  # slight commission shave per hop
            t_cur += timedelta(minutes=rng.randint(25, 110))  # rapid pass-through!

    # 3. Circular money flows (round-tripping cycles)
    cycles = [
        ["P009", "P010", "P011", "P009"],
        ["P002", "P004", "P010", "P002"],
        ["P003", "P011", "P009", "P003"],
        ["P001", "P009", "P010", "P001"],
    ]
    for c_idx in range(16):
        cyc = cycles[c_idx % len(cycles)]
        t_cur = base_date + timedelta(days=c_idx * 5 + 3, hours=14)
        amt = rng.uniform(95000, 240000)
        for i in range(len(cyc) - 1):
            add_txn(cyc[i], cyc[i + 1], amt, t_cur, "RTGS", "Consultancy / forex adjustment")
            amt *= 0.97
            t_cur += timedelta(hours=rng.randint(2, 10))

    # 4. Direct payouts from Lieutenants/Financiers to Couriers & Peripherals
    for _ in range(95):
        src = rng.choice(["P001", "P002", "P003", "P004", "P009", "P010", "P011"])
        dst = rng.choice(["P005", "P006", "P007", "P008", "P012", "P013", "P014", "P015"])
        t = base_date + timedelta(days=rng.randint(0, 88), hours=rng.randint(0, 23))
        add_txn(src, dst, rng.uniform(18000, 49500), t, rng.choice(["UPI", "IMPS"]), "Transport expense")

    # 5. Normal background transactions (~2,700)
    normal_ids = [f"P{i:03d}" for i in range(16, 251)]
    while len(txns) < 3000:
        src, dst = rng.sample(normal_ids, 2)
        t = base_date + timedelta(days=rng.randint(0, 89), hours=rng.randint(7, 22), minutes=rng.randint(0, 59))
        mode = rng.choices(["UPI", "NEFT", "IMPS"], weights=[0.72, 0.16, 0.12], k=1)[0]
        amt = rng.uniform(180, 14500) if mode == "UPI" else rng.uniform(5000, 75000)
        remark = rng.choice(
            ["Rent transfer", "Grocery payment", "Medical bill", "Vendor invoice", "Family support", "Utility bill"]
        )
        add_txn(src, dst, amt, t, mode, remark)

    txns.sort(key=lambda x: x["timestamp"])
    return txns


def generate_firs(rng: random.Random, persons: List[dict]) -> List[dict]:
    """Generate 60 unstructured FIR & police-report paragraphs (including Hinglish)."""
    person_map = {p["person_id"]: p for p in persons}

    def p_info(pid: str, use_alias: bool = False) -> Tuple[str, str, str, str]:
        p = person_map[pid]
        name = p["aliases"].split(";")[0] if (use_alias and p["aliases"]) else p["name"]
        return name, p["primary_phone"], p["vehicle_plate"], p["area"]

    # Crafted 28 ring-linked FIRs (demonstrating alias variants, phones, vehicles, orgs, Hinglish, events)
    ring_firs = [
        ("2026-08-06", "Indiranagar PS", "Bengaluru", "seizure", "NDPS Act Sec 21/29",
         lambda: (
             f"On 06/08/2026 during night patrolling near Indiranagar 100ft Rd, police intercepted a white SUV "
             f"{p_info('P005')[2]} driven by {p_info('P005')[0]} ({p_info('P005')[1]}). Seizure of 420g synthetic MDMA "
             f"concealed in Deccan Logistics Pvt Ltd cartons was recorded. Call logs showed repeated calls to "
             f"Mohd Irfan ({p_info('P002')[1]}) and Vikramjit Singh Gill."
         )),
        ("2026-08-11", "Shivajinagar PS", "Bengaluru", "smuggling", "BNS Sec 111",
         lambda: (
             f"Informer ne bataya ki white Scorpio {p_info('P002')[2]} raat 2 baje Shivajinagar Bus Stand ke paas "
             f"dekhi gayi. Suspect Mohammed Irfan Khan ({p_info('P002')[1]}) was coordinating parcel delivery with "
             f"Imran Pasha ({p_info('P006')[1]}) using UPI {person_map['P006']['upi_id']} for courier payout."
         )),
        ("2026-08-15", "Mangaluru North PS", "Mangaluru", "seizure", "NDPS Act Sec 22/29",
         lambda: (
             f"At Mangaluru New Port checkpoint on 15 Aug 2026, customs and local police detained Coastal Cargo Agency "
             f"van {p_info('P003')[2]}. Raghu Shetty ({p_info('P003')[0]}? No, alias of Raghavendra Shetty) and "
             f"Santosh Hegde ({p_info('P013')[1]}) fled before seizure of 1.8 kg contraband packets."
         )),
        ("2026-08-19", "Chickpet PS", "Bengaluru", "fraud", "PMLA Sec 3/4",
         lambda: (
             f"Intelligence unit flagged structured cash deposits at Chickpet Market Hub linked to Agarwal Traders "
             f"operated by Nitin Agarwal ({p_info('P010')[1]}, account {person_map['P010']['primary_account']}). "
             f"Over Rs. 2,40,000 was split into sub-50k transfers from Arjun Gowda and Imran Pasha to Harshvardhan Parekh."
         )),
        ("2026-08-23", "Koramangala PS", "Bengaluru", "arrest", "NDPS Act Sec 27A",
         lambda: (
             f"Acting on a tip-off near Koramangala 4th Block, officers arrested Sandeep Kulkarni ({p_info('P004')[1]}) "
             f"alongside Prakash Rao ({p_info('P014')[1]}). Vehicle {p_info('P004')[2]} contained ledger slips mentioning "
             f"Apex Pharma Chem and Vicky Bhai ({p_info('P001')[1]})."
         )),
        ("2026-08-27", "Yeshwanthpur PS", "Bengaluru", "extortion", "BNS Sec 308",
         lambda: (
             f"Yeshwanthpur TTMC godown ke caretaker Ramesh Babu ({p_info('P012')[1]}) ne complaint diya ki "
             f"Deepak Verma ({p_info('P008')[1]}, truck {p_info('P008')[2]}) aur Mohd Irfan ne hafta wasooli aur "
             f"godown space forcefully capture karne ki dhamki di."
         )),
        ("2026-09-02", "Mumbai Fort PS", "Mumbai", "fraud", "PMLA Sec 3/4",
         lambda: (
             f"ED-assisted inquiry at Fort Ballard Pier examined Metro Forex Traders owned by Harshvardhan Parekh "
             f"({p_info('P009')[1]}, {person_map['P009']['primary_account']}). Circular hawala transfers between Parekh Forex, "
             f"Farhan Siddiqui ({p_info('P011')[1]}), and Nitin Agarwal exceeded Rs. 14,00,000."
         )),
        ("2026-09-06", "Hubballi Town PS", "Hubballi", "smuggling", "NDPS Act Sec 20/29",
         lambda: (
             f"Highway patrol at Hubballi Old Yard intercepted cargo vehicle {p_info('P008')[2]} registered to Deepak Verma. "
             f"Driver admitted consignments originated from Raghavendra Shetty in Mangaluru and were routed to "
             f"Karthik Nair ({p_info('P007')[1]}) in Mysuru."
         )),
        ("2026-09-10", "KR Market PS", "Bengaluru", "assault", "BNS Sec 115",
         lambda: (
             f"Late-night scuffle reported near KR Market Flyover on 10-09-2026. Witnesses identified Imran Pasha "
             f"({p_info('P006')[1]}, bike {p_info('P006')[2]}) and Arjun Gowda assaulting a rival transporter over "
             f"missing consignment payments owed to Vikramjit Singh Gill."
         )),
        ("2026-09-14", "Hyderabad Begum Bazar PS", "Hyderabad", "fraud", "IPC 420 / 120B",
         lambda: (
             f"Begum Bazar Trade Hub unit raided shell office of Deccan Horizon Exports run by Farhan Siddiqui "
             f"({p_info('P011')[1]}, UPI {person_map['P011']['upi_id']}). Digital receipts linked Zaid Qureshi "
             f"({p_info('P015')[1]}) and Parekh Forex to layering transfers."
         )),
        ("2026-09-18", "Whitefield PS", "Bengaluru", "seizure", "NDPS Act Sec 25",
         lambda: (
             f"Search at Apex Pharma Chem warehouse in Whitefield ITPL managed by Prakash Rao ({p_info('P014')[1]}) "
             f"yielded 65 litres of precursor solvents. Sandeep Kulkarni ({p_info('P004')[1]}) visited the premises "
             f"in {p_info('P004')[2]} two days earlier."
         )),
        ("2026-09-22", "Mysuru Hebbal PS", "Mysuru", "arrest", "NDPS Act Sec 21",
         lambda: (
             f"Hebbal Industrial Area patrol arrested Karthik Nair ({p_info('P007')[1]}, car {p_info('P007')[2]}) "
             f"with 250g white powder. Phone forensics revealed shared burner IMEI with Raghu Shetty ({p_info('P003')[1]})."
         )),
        ("2026-09-26", "Electronic City PS", "Bengaluru", "smuggling", "BNS Sec 111",
         lambda: (
             f"Electronic City Phase 1 shed leased by Ramesh Babu ({p_info('P012')[1]}) was used as a night staging point. "
             f"CCTV captured {p_info('P005')[2]} and {p_info('P002')[2]} unloading sealed crates for Vicky Bhai."
         )),
        ("2026-10-01", "Andheri West PS", "Mumbai", "fraud", "IPC 420 / PMLA",
         lambda: (
             f"Zaid Qureshi ({p_info('P015')[1]}, {p_info('P015')[2]}) booked bogus air-cargo manifests via "
             f"Coastal Cargo Agency on instructions of Harshvardhan Parekh ({p_info('P009')[1]}) and Farhan Siddiqui."
         )),
        ("2026-10-05", "Indiranagar PS", "Bengaluru", "extortion", "BNS Sec 308 / 111",
         lambda: (
             f"Local club owner alleged Vikramjit Singh Gill alias Vicky Bhai ({p_info('P001')[1]}) and Sandy K "
             f"(Sandeep Kulkarni, {p_info('P004')[1]}) demanded protection money and forced distribution through "
             f"Agarwal Traders account {person_map['P010']['primary_account']}."
         )),
        ("2026-10-08", "Mangaluru Port PS", "Mangaluru", "smuggling", "Customs Act / NDPS",
         lambda: (
             f"Dock inspection by port security implicated Santosh Hegde ({p_info('P013')[1]}) in clearing uninspected "
             f"containers for Raghavendra Shetty ({p_info('P003')[1]}). Vehicle {p_info('P013')[2]} was spotted at Gate 4."
         )),
        ("2026-10-12", "Shivajinagar PS", "Bengaluru", "arrest", "BNS Sec 111",
         lambda: (
             f"Raat 01:40 hrs par Shivajinagar mein joint NCB-police team ne Mohd Irfan ({p_info('P002')[1]}) ke "
             f"associate Imran Pasha ko pakda. Unke paas se 3 burner SIMs aur {person_map['P002']['upi_id']} ki slips mili."
         )),
        ("2026-10-16", "Chickpet PS", "Bengaluru", "seizure", "PMLA Sec 3",
         lambda: (
             f"Cash seizure of Rs. 18.5 lakhs at Chickpet Market Hub from courier Arjun Gowda ({p_info('P005')[1]}) "
             f"outside shop of Nitin Agarwal ({p_info('P010')[1]}). Ledger noted 'Vicky Bhai settlement'."
         )),
        ("2026-10-19", "Koramangala PS", "Bengaluru", "seizure", "NDPS Act Sec 21",
         lambda: (
             f"Narcotics squad seized 310g MDMA near Koramangala 4th Block. Buyer's UPI trail led to Sandeep Kulkarni "
             f"({person_map['P004']['upi_id']}) and Prakash Rao ({p_info('P014')[1]})."
         )),
        ("2026-10-21", "Hubballi Town PS", "Hubballi", "assault", "BNS Sec 115",
         lambda: (
             f"Dispute at Hubballi Old Yard involving Deepak Verma ({p_info('P008')[1]}) and truckers over delayed "
             f"freight from Mangaluru New Port ordered by Raghu Shetty."
         )),
        ("2026-10-23", "Mumbai Fort PS", "Mumbai", "fraud", "PMLA Sec 4",
         lambda: (
             f"Audit of Metro Forex Traders revealed Harshvardhan Parekh ({p_info('P009')[1]}) routed Rs. 9.2 lakhs "
             f"received from Nitin Agarwal to Vikramjit Singh Gill ({person_map['P001']['primary_account']}) in 2 hours."
         )),
        ("2026-10-25", "Yeshwanthpur PS", "Bengaluru", "smuggling", "NDPS Act Sec 29",
         lambda: (
             f"Yeshwanthpur railway parcel check intercepted crates addressed to Deccan Logistics Pvt Ltd. "
             f"Sender phone matched Karthik Nair ({p_info('P007')[1]}) and receiver matched Mohammed Irfan Khan."
         )),
        ("2026-10-26", "Banjara Hills PS", "Hyderabad", "fraud", "BNS Sec 318",
         lambda: (
             f"Farhan Siddiqui ({p_info('P011')[1]}, {p_info('P011')[2]}) questioned regarding fictitious invoices "
             f"issued to Agarwal Traders and Metro Forex Traders."
         )),
        ("2026-10-27", "Indiranagar PS", "Bengaluru", "arrest", "BNS Sec 111 / NDPS",
         lambda: (
             f"Task force tracked luxury SUV {p_info('P001')[2]} near Indiranagar 100ft Rd linked to Vikramjit Singh Gill. "
             f"Tower dump placed Mohammed Irfan Khan and Sandeep Kulkarni at same spot at 02:15 IST."
         )),
        ("2026-10-28", "KR Market PS", "Bengaluru", "extortion", "BNS Sec 308",
         lambda: (
             f"KR Market merchant reported intimidation by Imran Pasha ({p_info('P006')[1]}) and Ramesh Babu "
             f"demanding weekly cut on behalf of Mohd Irfan."
         )),
        ("2026-10-29", "Andheri West PS", "Mumbai", "smuggling", "NDPS Act Sec 29",
         lambda: (
             f"Andheri West surveillance noted meeting between Zaid Qureshi ({p_info('P015')[1]}), Harshvardhan Parekh, "
             f"and Mangaluru liaison Raghavendra Shetty near Link Road."
         )),
        ("2026-10-29", "Whitefield PS", "Bengaluru", "fraud", "IPC 420 / NDPS",
         lambda: (
             f"Apex Pharma Chem billing check uncovered bogus solvent sales to Ramesh Babu and Prakash Rao "
             f"paid via {person_map['P010']['upi_id']}."
         )),
        ("2026-10-30", "Mysuru Hebbal PS", "Mysuru", "seizure", "NDPS Act Sec 22",
         lambda: (
             f"Follow-up raid at Mysuru lockup linked to Karthik Nair ({p_info('P007')[1]}) and Deepak Verma "
             f"({p_info('P008')[1]}) recovered 14 burner SIM cards and courier route maps."
         )),
    ]

    firs: List[dict] = []
    for idx, (dt, ps, city, ev_type, sec, text_fn) in enumerate(ring_firs, start=1):
        firs.append(
            {
                "fir_id": f"FIR{idx:03d}",
                "case_number": f"CR-{2026}-{100 + idx}",
                "date": dt,
                "police_station": ps,
                "city": city,
                "event_type": ev_type,
                "ipc_bns_section": sec,
                "report_text": text_fn(),
            }
        )

    # 32 unrelated normal / street incident FIRs involving background citizens
    normal_ids = [f"P{i:03d}" for i in range(16, 251)]
    street_templates = [
        ("theft", "BNS Sec 303", "Two-wheeler parked near {area} was reported stolen on {dt} by {name} ({phone}). Suspect fled on {veh}."),
        ("assault", "BNS Sec 115", "Altercation over parking space at {area} on {dt} between {name} ({phone}) and {name2} resulted in minor injuries."),
        ("fraud", "BNS Sec 318", "Complainant {name} ({phone}) reported an online KYC phishing scam transferring Rs. 18,500 from {acct} to an unknown UPI."),
        ("burglary", "BNS Sec 305", "Shop shutter lock broken at {area} on {dt}. Owner {name} ({phone}) reported missing electronics worth Rs. 45,000."),
        ("traffic_accident", "BNS Sec 281", "Minor collision involving vehicle {veh} near {area} on {dt} reported by {name} ({phone}). No fatalities."),
    ]
    base_dt = datetime(2026, 8, 2)
    for j in range(32):
        idx = 29 + j
        p1 = person_map[rng.choice(normal_ids)]
        p2 = person_map[rng.choice(normal_ids)]
        ev_type, sec, tmpl = rng.choice(street_templates)
        dt = (base_dt + timedelta(days=rng.randint(0, 88))).strftime("%Y-%m-%d")
        veh = p1["vehicle_plate"] or _make_vehicle(rng, p1["city"])
        txt = tmpl.format(
            area=p1["area"],
            dt=dt,
            name=p1["name"],
            name2=p2["name"],
            phone=p1["primary_phone"],
            veh=veh,
            acct=p1["primary_account"],
        )
        firs.append(
            {
                "fir_id": f"FIR{idx:03d}",
                "case_number": f"CR-{2026}-{100 + idx}",
                "date": dt,
                "police_station": f"{p1['city']} Central PS",
                "city": p1["city"],
                "event_type": ev_type,
                "ipc_bns_section": sec,
                "report_text": txt,
            }
        )

    return firs


def generate_social_media(rng: random.Random, persons: List[dict]) -> List[dict]:
    """Generate 150 social-media posts/messages with coded ring chatter."""
    person_map = {p["person_id"]: p for p in persons}
    base_dt = datetime(2026, 8, 1, 10, 0, 0)
    posts: List[dict] = []

    handles = {
        p["person_id"]: "@" + p["name"].lower().split()[0] + "_" + p["person_id"].lower()
        for p in persons
    }

    coded_templates = [
        ("P001", "P002", "Tell @mohammed_p002 white consignment clears tonight at 01:30. Use spare line {ph}."),
        ("P002", "P005", "@arjun_p005 reach Yeshwanthpur dock before 2 AM. Ping {ph} once loaded."),
        ("P003", "P007", "@karthik_p007 coastal crate cleared gate 4. Handover at Hubballi cross."),
        ("P004", "P014", "@prakash_p014 party stock needed for weekend Koramangala VIP lounge."),
        ("P010", "P009", "@harshvardhan_p009 48k packets x5 settled in Chickpet book. Clear Mumbai side."),
        ("P009", "P011", "@farhan_p011 route 3.2L via Begum Bazar shell invoice before 4 PM."),
        ("P006", "P002", "@mohammed_p002 parcel dropped at KR Market shed. New SIM active on {ph}."),
        ("P008", "P003", "@raghavendra_p003 Hubballi yard clear. Driver waiting on {ph}."),
        ("P011", "P015", "@zaid_p015 air manifest updated for Coastal Cargo. Confirm receipt."),
        ("P005", "P012", "@ramesh_p012 open Electronic City shutter at 01:15 sharp."),
        ("P013", "P003", "@raghavendra_p003 port shift supervisor changed, switch to burner {ph}."),
        ("P004", "P001", "@vikramjit_p001 Indiranagar meeting locked for 23:45. {ph} only."),
    ]

    for i in range(42):
        src, tgt, tmpl = coded_templates[i % len(coded_templates)]
        ts = base_dt + timedelta(days=rng.randint(0, 88), hours=rng.randint(19, 23), minutes=rng.randint(0, 59))
        ph = person_map[src]["primary_phone"]
        posts.append(
            {
                "post_id": f"SOC{i + 1:04d}",
                "platform": rng.choice(["Telegram", "Instagram", "X", "EncryptedChat"]),
                "handle": handles[src],
                "person_id": src,
                "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                "content": tmpl.format(ph=ph),
                "mentioned_handles": handles[tgt],
                "linked_phone": ph,
                "city": person_map[src]["city"],
            }
        )

    normal_ids = [f"P{i:03d}" for i in range(16, 251)]
    normal_msgs = [
        "Traffic jam near Silk Board again today, taking metro.",
        "Great filter coffee at Indiranagar this morning!",
        "Looking for a 2BHK rental near Whitefield ITPL, DM leads.",
        "Cricket match screening tonight with college gang {mention}.",
        "Wholesale textile stock arrived, reach out on {ph} for orders.",
        "Happy Diwali prep starting early in Chickpet market!",
        "Monsoon rain flooding KR Market underpass, drive safe {mention}.",
    ]
    for i in range(42, 150):
        src = rng.choice(normal_ids)
        tgt = rng.choice(normal_ids)
        ts = base_dt + timedelta(days=rng.randint(0, 88), hours=rng.randint(8, 21), minutes=rng.randint(0, 59))
        msg = rng.choice(normal_msgs).format(mention=handles[tgt], ph=person_map[src]["primary_phone"])
        posts.append(
            {
                "post_id": f"SOC{i + 1:04d}",
                "platform": rng.choice(["Instagram", "X", "Facebook"]),
                "handle": handles[src],
                "person_id": src,
                "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                "content": msg,
                "mentioned_handles": handles[tgt] if "@" in msg else "",
                "linked_phone": person_map[src]["primary_phone"] if "{ph}" in msg else "",
                "city": person_map[src]["city"],
            }
        )

    posts.sort(key=lambda x: x["timestamp"])
    return posts


def generate_criminal_history(rng: random.Random, persons: List[dict]) -> List[dict]:
    """Generate ~65 prior criminal history rows with co-accused links."""
    records: List[dict] = []
    rec_id = 1

    # Prior syndicate cases linking ring members across years
    ring_cases = [
        ("P001", "CR-2023-412", 2023, "NDPS Act Sec 21/29", "Narcotics Trafficking", "Accused", "P002;P004", "Indiranagar PS"),
        ("P002", "CR-2023-412", 2023, "NDPS Act Sec 21/29", "Narcotics Trafficking", "Accused", "P001;P004", "Indiranagar PS"),
        ("P004", "CR-2023-412", 2023, "NDPS Act Sec 21/29", "Narcotics Trafficking", "Accused", "P001;P002", "Indiranagar PS"),
        ("P001", "CR-2024-889", 2024, "PMLA Sec 3/4", "Hawala & Money Laundering", "Accused", "P009;P010", "Bengaluru EOW"),
        ("P009", "CR-2024-889", 2024, "PMLA Sec 3/4", "Hawala & Money Laundering", "Accused", "P001;P010", "Bengaluru EOW"),
        ("P010", "CR-2024-889", 2024, "PMLA Sec 3/4", "Hawala & Money Laundering", "Accused", "P001;P009", "Bengaluru EOW"),
        ("P003", "CR-2022-195", 2022, "Customs Act Sec 135", "Port Smuggling", "Convict", "P013", "Mangaluru Port PS"),
        ("P013", "CR-2022-195", 2022, "Customs Act Sec 135", "Port Smuggling", "Acquitted", "P003", "Mangaluru Port PS"),
        ("P002", "CR-2024-510", 2024, "BNS Sec 111", "Organized Crime", "Accused", "P005;P006", "Shivajinagar PS"),
        ("P005", "CR-2024-510", 2024, "BNS Sec 111", "Organized Crime", "Convict", "P002;P006", "Shivajinagar PS"),
        ("P006", "CR-2024-510", 2024, "BNS Sec 111", "Organized Crime", "Accused", "P002;P005", "Shivajinagar PS"),
        ("P007", "CR-2025-114", 2025, "NDPS Act Sec 20", "Narcotics Courier", "Absconding", "P003;P008", "Hubballi Town PS"),
        ("P008", "CR-2025-114", 2025, "NDPS Act Sec 20", "Narcotics Courier", "Accused", "P003;P007", "Hubballi Town PS"),
        ("P011", "CR-2024-730", 2024, "IPC 420 / 120B", "Shell Company Fraud", "Accused", "P009;P015", "Hyderabad CCS"),
        ("P015", "CR-2024-730", 2024, "IPC 420 / 120B", "Shell Company Fraud", "Accused", "P009;P011", "Hyderabad CCS"),
        ("P012", "CR-2021-308", 2021, "IPC 384", "Extortion", "Convict", "P002", "Yeshwanthpur PS"),
        ("P014", "CR-2025-229", 2025, "NDPS Act Sec 25", "Precursor Diversion", "Accused", "P004", "Whitefield PS"),
        ("P005", "CR-2025-601", 2025, "IPC 379", "Vehicle Theft", "Convict", "", "KR Market PS"),
        ("P008", "CR-2023-774", 2023, "IPC 323", "Highway Assault", "Convict", "", "Hubballi Town PS"),
        ("P010", "CR-2022-044", 2022, "FEMA Sec 13", "Forex Violation", "Convict", "P009", "Chickpet PS"),
    ]
    for pid, cno, yr, sec, cat, status, co, ps in ring_cases:
        records.append(
            {
                "record_id": f"HIST{rec_id:04d}",
                "person_id": pid,
                "case_number": cno,
                "year": yr,
                "ipc_bns_section": sec,
                "offense_category": cat,
                "status": status,
                "co_accused_ids": co,
                "police_station": ps,
            }
        )
        rec_id += 1

    # Background minor cases for random citizens
    normal_ids = [f"P{i:03d}" for i in range(16, 251)]
    offenses = [
        ("IPC 379", "Petty Theft"),
        ("BNS Sec 281", "Rash Driving"),
        ("IPC 420", "Cheque Bounce / Civil Fraud"),
        ("IPC 323", "Neighborhood Dispute"),
    ]
    for _ in range(45):
        pid = rng.choice(normal_ids)
        sec, cat = rng.choice(offenses)
        yr = rng.randint(2019, 2025)
        records.append(
            {
                "record_id": f"HIST{rec_id:04d}",
                "person_id": pid,
                "case_number": f"CR-{yr}-{rng.randint(100, 999)}",
                "year": yr,
                "ipc_bns_section": sec,
                "offense_category": cat,
                "status": rng.choice(["Acquitted", "Accused", "Convict"]),
                "co_accused_ids": "",
                "police_station": f"{next(p['city'] for p in persons if p['person_id'] == pid)} PS",
            }
        )
        rec_id += 1

    return records


def _write_csv(path: Path, rows: List[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _load_sqlite(
    db_path: Path,
    persons: List[dict],
    cdr: List[dict],
    txns: List[dict],
    firs: List[dict],
    social: List[dict],
    history: List[dict],
) -> None:
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS persons (
                person_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                aliases TEXT,
                age INTEGER,
                area TEXT,
                city TEXT,
                occupation TEXT,
                primary_phone TEXT,
                primary_account TEXT,
                upi_id TEXT,
                vehicle_plate TEXT,
                is_synthetic INTEGER DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS cdr (
                call_id TEXT PRIMARY KEY,
                caller_id TEXT,
                caller_number TEXT,
                receiver_id TEXT,
                receiver_number TEXT,
                timestamp TEXT,
                duration_sec INTEGER,
                tower_location TEXT,
                tower_city TEXT,
                tower_lat REAL,
                tower_lon REAL,
                imei TEXT
            );
            CREATE TABLE IF NOT EXISTS transactions (
                txn_id TEXT PRIMARY KEY,
                from_account TEXT,
                from_person_id TEXT,
                to_account TEXT,
                to_person_id TEXT,
                amount REAL,
                timestamp TEXT,
                mode TEXT,
                remarks TEXT
            );
            CREATE TABLE IF NOT EXISTS fir_reports (
                fir_id TEXT PRIMARY KEY,
                case_number TEXT,
                date TEXT,
                police_station TEXT,
                city TEXT,
                event_type TEXT,
                ipc_bns_section TEXT,
                report_text TEXT
            );
            CREATE TABLE IF NOT EXISTS social_media (
                post_id TEXT PRIMARY KEY,
                platform TEXT,
                handle TEXT,
                person_id TEXT,
                timestamp TEXT,
                content TEXT,
                mentioned_handles TEXT,
                linked_phone TEXT,
                city TEXT
            );
            CREATE TABLE IF NOT EXISTS criminal_history (
                record_id TEXT PRIMARY KEY,
                person_id TEXT,
                case_number TEXT,
                year INTEGER,
                ipc_bns_section TEXT,
                offense_category TEXT,
                status TEXT,
                co_accused_ids TEXT,
                police_station TEXT
            );
            CREATE TABLE IF NOT EXISTS ingested_entities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id TEXT,
                entity_type TEXT,
                entity_value TEXT,
                resolved_person_id TEXT,
                confidence REAL,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                actor TEXT NOT NULL,
                action TEXT NOT NULL,
                details TEXT
            );
            """
        )

        def insert_rows(table: str, rows: List[dict]) -> None:
            if not rows:
                return
            cols = list(rows[0].keys())
            placeholders = ", ".join(["?"] * len(cols))
            sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})"
            cur.executemany(sql, [tuple(r[c] for c in cols) for r in rows])

        insert_rows("persons", persons)
        insert_rows("cdr", cdr)
        insert_rows("transactions", txns)
        insert_rows("fir_reports", firs)
        insert_rows("social_media", social)
        insert_rows("criminal_history", history)
        cur.execute(
            "INSERT INTO audit_log (timestamp, actor, action, details) VALUES (?, ?, ?, ?)",
            (
                datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
                "System-Seed",
                "SYNTHETIC_DATASET_GENERATED",
                json.dumps({"persons": len(persons), "cdr": len(cdr), "transactions": len(txns), "firs": len(firs)}),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def generate_all_data(
    output_dir: Path = DEFAULT_DATA_DIR,
    db_path: Path = DEFAULT_DB_PATH,
    seed: int = 42,
) -> Dict[str, int]:
    """Generate all synthetic datasets, write CSV/TXT/JSON files, and load SQLite."""
    output_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)

    persons, person_phones, person_imeis = generate_persons(rng)
    cdr = generate_cdr(rng, persons, person_phones, person_imeis)
    txns = generate_transactions(rng, persons)
    firs = generate_firs(rng, persons)
    social = generate_social_media(rng, persons)
    history = generate_criminal_history(rng, persons)

    _write_csv(output_dir / "persons.csv", persons)
    _write_csv(output_dir / "cdr.csv", cdr)
    _write_csv(output_dir / "transactions.csv", txns)
    _write_csv(output_dir / "fir_reports.csv", firs)
    _write_csv(output_dir / "social_media.csv", social)
    _write_csv(output_dir / "criminal_history.csv", history)

    # Also write plain-text firs.txt
    fir_txt_lines = [
        "# SYNTHETIC POLICE FIR & INTELLIGENCE REPORTS (SIH 2026 | PS 26189)",
        "# ALL NAMES, NUMBERS, ACCOUNTS & CASES ARE 100% SYNTHETIC.\n",
    ]
    for f in firs:
        fir_txt_lines.append(
            f"[{f['fir_id']} | {f['case_number']} | {f['date']} | {f['police_station']}, {f['city']} | {f['ipc_bns_section']}]\n"
            f"{f['report_text']}\n"
        )
    (output_dir / "firs.txt").write_text("\n".join(fir_txt_lines), encoding="utf-8")

    # Ground-truth file for automated benchmark testing ONLY
    gt = [
        {"person_id": m["person_id"], "name": m["name"], "role": m["role"]}
        for m in PLANTED_RING
    ]
    (output_dir / "ground_truth_ring.json").write_text(json.dumps(gt, indent=2), encoding="utf-8")

    _load_sqlite(db_path, persons, cdr, txns, firs, social, history)

    return {
        "persons": len(persons),
        "cdr": len(cdr),
        "transactions": len(txns),
        "fir_reports": len(firs),
        "social_media": len(social),
        "criminal_history": len(history),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate synthetic NetraGraph datasets.")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    counts = generate_all_data(seed=args.seed)
    print("NetraGraph SYNTHETIC dataset generated successfully:", counts)
