#!/usr/bin/env python
from ecmwfapi import ECMWFDataServer
from argparse import ArgumentParser
import calendar 

def get_month_dates(year, month):
    # Get the number of days in the given month and year
    num_days = calendar.monthrange(int(year), int(month))[1]
    
    # Create start and end date strings
    start_date = f"{year}-{month}-01"
    end_date = f"{year}-{month}-{num_days}"
    
    return f"{start_date}/to/{end_date}"

def validate_date(year: str, month: str) -> bool:
    # Check if year is a 4-digit string
    if len(year) != 4 or not year.isdigit():
        raise "Year should be a 4-digit number"

    # Check if month is a 2-digit string between "01" and "12"
    if len(month) != 2 or not month.isdigit() or not (1 <= int(month) <= 12):
        raise "Month should be in 2-digit number (ex. 01 for Jan, 12 for Dec)"

parser = ArgumentParser(
    prog='raw dataset for AR model',
    description='Input')

parser.add_argument('year', type=str)   # positional argument
parser.add_argument('month', type=str)  # positional argument

args = parser.parse_args()

server = ECMWFDataServer()

server.retrieve({
    "class": "s2",
    "dataset": "s2s",
    "date": get_month_dates(args.year, args.month),
    "expver": "prod",
    "levelist": "200/300/500/700/850/925/1000",
    "levtype": "pl",
    "model": "glob",
    "origin": "anso",
    "param": "131/132/133",
    "step": "24/48/72/96/120/144/168/192/216/240/264/288/312/336/360/384/408/432/456/480/504/528/552/576/600/624/648/672/696/720/744/768/792/816/840/864/888/912/936/960/984/1008/1032/1056/1080/1104/1128/1152/1176/1200/1224/1248/1272/1296/1320/1344/1368/1392/1416/1440/1464/1488/1512/1536/1560",
    "stream": "enfo",
    "time": "00:00:00",
    "type": "cf",
    "target": f"IAP{args.year}{args.month}.grib"
})