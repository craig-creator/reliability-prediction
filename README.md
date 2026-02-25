# Telcordia SR-332 Reliability Prediction Tool

A comprehensive reliability prediction tool based on the Telcordia SR-332 standard for electronic systems. This tool allows you to import Bill of Materials (BOM) data in CSV format, map columns, and construct hierarchical reliability models with Reliability Block Diagram (RBD) visualization.

## Features

- **CSV Import**: Import BOM data from CSV files with flexible column mapping
- **Hierarchical Modeling**: Support for multi-level assemblies and components
- **SR-332 Calculations**: Implements Method I, II, and III reliability prediction methods
- **Reliability Block Diagrams**: Visual representation of high-level assemblies
- **Comprehensive Reporting**: Detailed reliability metrics and summaries
- **Interactive UI**: User-friendly Streamlit web interface

## Installation

1. Install Python 3.8 or higher
2. Install required packages:

```bash
pip install -r requirements.txt
```

## Usage

1. Start the application:

```bash
streamlit run app.py
```

2. The application will open in your web browser (typically at http://localhost:8501)

3. Upload your BOM CSV file using the sidebar

4. Map the CSV columns to the required fields:
   - **Level**: Hierarchy level (1 = Top Level, 2 = Sub-assembly, 3+ = Components)
   - **Item_Name**: Name of the item
   - **Part_Number**: Part number/identifier
   - **Quantity**: Number of units
   - **Category**: Component category
   - **Environment**: Environmental condition code
   - **Temp_C**: Operating temperature in Celsius
   - **Method**: SR-332 Method (I, II, or III)
   - **Parent**: (Optional) Parent assembly name

5. Click "Build Reliability Model" to process the data

6. Explore the results in the different tabs:
   - **Overview**: System-level reliability metrics
   - **Reliability Block Diagram**: Visual RBD representation
   - **Component Details**: Detailed component-level data
   - **Summary Report**: Comprehensive reliability report

## CSV Format

The tool expects a CSV file with the following columns (see `example_bom.csv` for reference):

| Column | Description | Example |
|--------|-------------|---------|
| Level | Hierarchy level (integer) | 1, 2, 3 |
| Item_Name | Name of the item | "Power Module" |
| Part_Number | Part identifier | "PWR-100" |
| Quantity | Number of units | 1, 4, 10 |
| Category | Component category | "Microcircuit", "Capacitor Ceramic", "Assembly" |
| Environment | Environmental code | GB, GF, GM, NS, NU, AIC, AIF, AUC, AUF, ARW, SF, MF |
| Temp_C | Operating temperature (°C) | 25, 40, 50 |
| Method | SR-332 Method | I, II, III |
| Parent | (Optional) Parent assembly name | "Main System" |

### Supported Categories

- Microcircuit
- Capacitor Ceramic (or Capacitor, Ceramic)
- Capacitor Electrolytic (or Capacitor, Electrolytic)
- Resistor Fixed (or Resistor, Fixed)
- Resistor Variable (or Resistor, Variable)
- Inductor
- Diode
- Transistor
- Connector
- Crystal
- Relay
- Switch
- Transformer
- Assembly

### Environmental Codes

- **GB**: Ground Benign
- **GF**: Ground Fixed
- **GM**: Ground Mobile
- **NS**: Naval Sheltered
- **NU**: Naval Unsheltered
- **AIC**: Airborne Inhabited Cargo
- **AIF**: Airborne Inhabited Fighter
- **AUC**: Airborne Uninhabited Cargo
- **AUF**: Airborne Uninhabited Fighter
- **ARW**: Airborne Rotary Wing
- **SF**: Space Flight
- **MF**: Missile Flight

### SR-332 Methods

- **Method I**: Generic failure rates from SR-332 tables
- **Method II**: Generic rates combined with laboratory test data
- **Method III**: Field data from identical or similar items

## Reliability Metrics

The tool calculates and displays:

- **Failure Rate**: In FITs (Failures in Time per 10^9 hours)
- **MTTF**: Mean Time To Failure (hours and years)
- **Reliability**: Probability of survival over time (e.g., 1 year)

## Example

See `example_bom.csv` for a sample BOM file that demonstrates the expected format.

## Notes

- This tool implements a simplified version of Telcordia SR-332. For production use, consult the full SR-332 standard for complete failure rate tables and calculation methods.
- Assembly failure rates are calculated as the sum of their child components' failure rates.
- The Reliability Block Diagram shows serial relationships between assemblies (all must function for system success).

## Deployment

This app can be deployed to various platforms. See [DEPLOYMENT.md](DEPLOYMENT.md) for detailed instructions.

### Quick Deploy to Streamlit Cloud (Recommended)

1. Push your code to GitHub (already done ✅)
2. Go to [Streamlit Cloud](https://streamlit.io/cloud)
3. Sign in with GitHub
4. Click "New app" → Select your repository
5. Set main file to `app.py`
6. Click "Deploy"

Your app will be live in minutes!

### Docker Deployment

```bash
docker build -t reliability-prediction .
docker run -p 8501:8501 reliability-prediction
```

See [DEPLOYMENT.md](DEPLOYMENT.md) for more deployment options.

## License

This tool is provided as-is for reliability prediction purposes.
