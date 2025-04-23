#!/bin/bash

# Check if the correct number of arguments is provided
if [ "$#" -lt 3 ]; then
    echo "Usage: $0 year month week [model]"
    exit 1
fi

# Assign arguments to variables
YEAR=$1
MONTH=$2
WEEK=$3

# Assign optional model argument if provided
MODEL=""
if [ "$#" -eq 4 ]; then
    MODEL=$4
fi

# (1) Run the Python program to generate download script
if [ -z "$MODEL" ]; then
    python code/generate_download_script.py $YEAR $MONTH $WEEK
else
    python code/generate_download_script.py $YEAR $MONTH $WEEK --model $MODEL
fi

# (2) Run the download script which is just generated from step (1)
python "code/gpt-generated/download_${MODEL}_${YEAR}_${MONTH}_week${WEEK}.py"

# (3) Generate IVT from downloaded raw data (grib file) 
python code/generate_IVT.py --year $YEAR --month $MONTH --week $WEEK --model $MODEL

# (4) Generate IVT 
python code/generate_IVT.py --year $YEAR --month $MONTH --week $WEEK --model $MODEL
