Welcome to the Climate Report Demo repository! This project is structured into two main components:

![alt text](image.png)

## 1. Report Generation (`app/report-generate` - Python)

This component is a Python pipeline that automates the generation of climate reports. It performs the following tasks:
  1. **Data Download**: Retrieves raw climate data from a designated server. (`app/report-generate/code/download_data.py`)
  2. **Data Processing**: Processes the downloaded data to extract relevant climate information, including atmospheric river (AR) visualizations. (`app/report-generate/code/[generate_IVT.py|predict_AR.py|visualize_AR.py]`)
  3. **Report Generation**: Utilizes OpenAI APIs to generate sections of the climate report. (`app/report-generate/code/generate_report.py`)
  4. **MDX Conversion**: Converts the generated content into an MDX file format for seamless integration with the frontend. (`app/report-generate/code/generate_report.py`)

## 2. Frontend Application (Next.js)

The remaining part of the repository comprises a Next.js frontend that:
- Compiles the generated MDX files.
- Renders them as a collection of report pages.

## Set up

In order to launch the demo webpage, run the following command after cloning this repository.
```shell
npm i
npm run dev
```

For report generation pipeline, please refer to the `readme.md` file in the `app/report-generate/` directory. 

