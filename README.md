# Automated pH Event Frame Generator
The Automated pH Event Frame Generator is a simple script designed to automatically analyze raw data pulled from OSI PI Historian and generate a report which includes event frames, stabilization times, passing and failing indications, and estimated stabilization based on different tolerance levels. 
---

## Features

### **CORE FUNCTIONALITY**
The core functionality of this script is to search raw but structed data from OSI PI Historian (it is expecting a specific workbook structure), and based on this information, generate a set of batches with timestamps, a set of calibration events within each batch, individual buffer standard attempts within each calibration event, and status, stabilization, and tolerance guidance of each buffer.

---

## 🧱 Tech Stack

| Component | Technology |
|-------------------|-------------------------|
| Frontend Framework | TKinter |
| Python | Version 3.14.1 |

---

## 📂 Project Structure

```yaml
AUTOMATED-PH-EVENT-FRAMES/
│
├── Auto pH Data Pull.py
└── README.md
```

---

## ⚙️ Installation & Setup
### 1. Python Environment

It is recommended to utilize Python 3.14 or higher.

### 2. Clone Repository

```bash
git clone https://github.com/shimmyinc89/AUTOMATED-PH-EVENT-FRAMES.git
cd AUTOMATED-PH-EVENT-FRAMES
```

### 3. Create & Activate a Virtual Environment

```bash
python -m venv venv
.\vev\Scripts\activate
```
***Note: Verify your terminal displays*** $${\color{green} (venv)}$$ ***to ensure the virtual environment was activated.***

---

### 4. Execute Script

Prior to executing the script, it is beneficial to delete the existing pkl files so the script can auto-generate them and point to the correct location.

```bash
FHX Auto pH Data Pull.py
```
If an execution failure occurs, try utilizing the full python path to ensure utilization of correct Python:
```bash
.\venv\Scripts\python.exe -m Auto pH Data Pull.py
```

### 5. GUI Interaction

The GUI will popup, providing the user with an input file to utilize for building the event frames, an output file for generating the event frames, a kickoff button for generating the event frames, and a log section for auditing the generation.  
<img src=resources/Initial_screen.png/>

Once the input file and output file has been selected, simply click the ✅***$${\color{green} Generate All Event Frames}$$*** button and the log will detail every search and event generation.

---

## Script Overview

The Automated pH Event Frame Generator utilizes pandas to support the analysis and organization of the OSI PI Historian raw data, as well as the generation of the associated report.  

### Event Frame Extractions

The script creates multiple event frames to identify the specific automated pH calibration occurring. The following event frames are created to support the overall stabilization and tolerance tracking:
- Batch Frames
- Phase Frames
- Equipment Module State Frames
- Buffer Result Frames

These frames are utilized to create time events for execution of each buffer with a correlation of the associated temperature of the pH probe. 

### Per Buffer Analysis

After creation of the event frames, a table with each batch's buffer calibration sets is generated. Within this table, the last known pH and probe Temperature is indicated during each buffer calibration, as well as modelling of a passing or failing status based on different tolerance levels. Finally, an indication is given to what the pH and probe Temperature are at the two minute mark of the calibration for each buffer.  

---

## Purpose

The Core purpose of this script is to support analysis of automated pH data to help identify failure modes and improvements to the automated system. With that in mind, this script was built to circumvent the internal building within OSI PI Historian of this functionality due to time contraints (the lead time for propietary design was 1-2 months and scripting was developed within 1-3 days). The script is expecting a very specific configuration of the raw data that is gathered via an excel compressed data pull from OSI PI Historian. Reference the below document for an example of the expected structure:

[Raw Data Example Structure](resources/Raw Data Example Structure.xlsx)

## 🤝 Contributions

All contributions are welcome, via pull requests. This script is limited in its scope and is continually evolving with support of multiple module types.

## License

MIT License - free to use & modify!
