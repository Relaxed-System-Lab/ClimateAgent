#!/usr/bin/env python
from ecmwfapi import ECMWFDataServer

server = ECMWFDataServer()

server.retrieve({
    "class": "s2",
    "dataset": "s2s",
    "date": "2025-04-02/2025-04-30",
    "expver": "prod",
    "levtype": "sfc",
    "model": "glob",
    "origin": "sbsj",
    "param": "228002",
    "step": "24/48/72/96/120/144/168/192/216/240/264/288/312/336/360/384/408/432/456/480/504/528/552/576/600/624/648/672/696/720/744/768/792/816/840",
    "stream": "enfo",
    "time": "00:00:00",
    "type": "cf",
    "target": "output.grib"
})