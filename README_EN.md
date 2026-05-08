# Quality Indicator Correlation Anomaly Detective Ledger

## Project Overview

**Quality Indicator Correlation Anomaly Detective Ledger** is an analysis tool for hospital quality control departments. It performs multi-dimensional correlation analysis on HIS fee ledgers, prescription review data, and hospitalization indicator data to automatically detect anomalous correlation patterns between indicators, generating "anomaly story chains" as a ledger to help quality control staff quickly identify root causes.

## Core Features

- **Multi-source Data Integration**: Supports loading and standardization of HIS fee ledgers, prescription reviews, and hospitalization indicator data
- **Correlation Analysis**: Calculates Pearson correlation coefficients between indicators and detects time-lagged correlations
- **Anomaly Co-occurrence Detection**: Identifies patterns where multiple indicators deviate from normal ranges within the same time window
- **Rule Engine**: Marks anomaly groups based on threshold, sequence, and causal rules
- **Narrative Generation**: Generates readable story chain descriptions for each anomaly group (includes LLM-assisted generation mode)
- **Ledger Query**: Supports multi-dimensional filtering by department, time, and anomaly severity
- **Report Export**: Supports CSV/Excel/PDF format export

## Technical Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│              Quality Indicator Correlation Anomaly Detective Ledger │
└─────────────────────────────────────────────────────────────────────┘

                              ┌─────────────────┐
                              │    CLI Entry     │
                              │   (src/cli.py)   │
                              └────────┬────────┘
                                       │
                    ┌──────────────────┼──────────────────┐
                    │                  │                  │
            ┌───────▼───────┐  ┌───────▼───────┐  ┌───────▼───────┐
            │   Flask API   │  │ Visualization │  │  Report Export│
            │   (src/api/)  │  │(visualizers/)│  │ (exporters/)  │
            └───────────────┘  └───────────────┘  └───────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│                        Analysis Engine Layer (engines/)              │
├─────────────────────────────────────────────────────────────────────┤
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐     │
│  │ Indicator       │  │ Correlation      │  │ Anomaly Rule    │     │
│  │ Calculator      │  │ Analyzer         │  │ Engine          │     │
│  │ indicator_      │  │ correlation_     │  │ anomaly_rule_  │     │
│  │ calculator.py   │  │ analyzer.py     │  │ engine.py      │     │
│  └────────┬────────┘  └────────┬────────┘  └────────┬────────┘     │
│           │                     │                    │              │
│           └─────────────────────┼────────────────────┘              │
│                                 │                                   │
│           ┌─────────────────────┼─────────────────────┐            │
│           │                     │                     │            │
│  ┌────────▼────────┐  ┌────────▼────────┐  ┌────────▼────────┐    │
│  │  Severity Score │  │  Root Cause     │  │  Ledger Stats   │    │
│  │  Engine        │  │  Tracer         │  │                 │    │
│  │ severity_scorer│  │ root_cause_    │  │ ledger_stats   │    │
│  │ .py             │  │ tracer.py      │  │ .py           │    │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│                         Data Adapter Layer (adapters/)              │
├─────────────────────────────────────────────────────────────────────┤
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐     │
│  │ HIS Fee        │  │ Prescription    │  │ Hospitalization │     │
│  │ Adapter        │  │ Adapter         │  │ Adapter         │     │
│  │ his_fee_        │  │ emr_prescrip-   │  │ hospitalization_│    │
│  │ adapter.py     │  │ tion_adapter.py│  │ adapter.py     │     │
│  └────────┬────────┘  └────────┬────────┘  └────────┬────────┘     │
│           │                     │                    │              │
│           └─────────────────────┼────────────────────┘              │
│                                 │                                   │
│                        ┌────────▼────────┐                         │
│                        │  Data Validator │                         │
│                        │data_validator.py│                         │
│                        └────────┬────────┘                         │
│                                 │                                   │
└─────────────────────────────────┼───────────────────────────────────┘
                                  │
┌─────────────────────────────────┼───────────────────────────────────┐
│                      Narrative Generation Layer (generators/)        │
├─────────────────────────────────┼───────────────────────────────────┤
│                        ┌────────▼────────┐                         │
│                        │  Narrator       │                         │
│                        │  (narrator.py)  │                         │
│                        │ LLM + Rule Fallback│                       │
│                        └─────────────────┘                         │
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│                          Storage Layer (storages/)                   │
├─────────────────────────────────────────────────────────────────────┤
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐       │
│  │  Anomaly Event  │  │  SQLite Database │  │ Narrative       │       │
│  │  Storage       │◄─┤ (quality_       │  │ Persistence     │       │
│  │ anomaly_        │  │ ledger.db)      │  │ (narratives)    │       │
│  │ storage.py     │  └─────────────────┘  └─────────────────┘     │
│  └─────────────────┘                                                  │
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│                        Pipeline Layer (pipelines/)                    │
├─────────────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │                    AnalysisPipeline                          │    │
│  │  Load → Calculate → Correlate → Mark → Narrate → Store      │    │
│  └─────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘

src/
├── adapters/          # Data adapter layer
│   ├── base.py
│   ├── his_fee_adapter.py
│   ├── emr_prescription_adapter.py
│   └── hospitalization_adapter.py
├── engines/           # Analysis engine layer
│   ├── indicator_calculator.py
│   ├── correlation_analyzer.py
│   ├── anomaly_rule_engine.py
│   ├── severity_scorer.py
│   ├── root_cause_tracer.py
│   └── ledger_stats.py
├── generators/        # Narrative generator
│   └── narrator.py
├── storages/          # Storage layer
│   └── anomaly_storage.py
├── visualizers/       # Visualization layer
│   └── terminal_visualizer.py
├── exporters/         # Exporter
│   └── pdf_exporter.py
├── pipelines/         # Pipeline orchestration
│   └── analysis_pipeline.py
├── validators/        # Data validation
│   └── data_validator.py
├── api/               # Flask API layer
│   ├── app.py
│   ├── routes.py
│   ├── models.py
│   └── middleware.py
├── config.py          # Configuration management
├── logging_config.py  # Logging configuration
├── db.py              # Database initialization
└── cli.py             # CLI entry point
```

## API Usage

### Start API Service

```bash
# Set environment variables (optional)
export PORT=5000
export FLASK_DEBUG=true
export DB_PATH=data/quality_ledger.db

# Start service
python -m src.api.app
```

Access `http://localhost:5000/health` to verify after starting.

### API Endpoints

#### Health Check
```
GET /health
```
Returns service status.

#### Execute Analysis
```
POST /api/analyze
Content-Type: application/json

{
    "correlation_threshold": 0.7,
    "max_lag_days": 60,
    "data_dir": "data/sample/"
}
```

#### Query Anomaly Groups
```
GET /api/query?dept=内科&severity=高&limit=10
GET /api/query?start_date=2024-01-01&end_date=2024-12-31
```

#### Export Data
```
GET /api/export?format=csv
GET /api/export?format=json
GET /api/export?dept=内科&severity=高
```

#### Statistics
```
GET /api/stats
```

#### Anomaly Group Details
```
GET /api/groups/{group_id}
```

### API Response Format

Success response:
```json
{
    "success": true,
    "data": { ... }
}
```

Error response:
```json
{
    "success": false,
    "error": "Error message"
}
```

## CLI Usage Examples

### Complete Analysis Flow Example

```bash
# 1. Generate mock data
$ python data/generate_mock_data.py
Generating mock data...
  - HIS fee ledger: Generated (data/sample/his_fee_data.json)
  - Prescription review data: Generated (data/sample/prescription_data.json)
  - Hospitalization indicator data: Generated (data/sample/hospitalization_data.json)

# 2. Execute full analysis
$ python -m src.cli analyze
============================================================
Quality Indicator Correlation Anomaly Detective Ledger - Full Analysis
============================================================

[1/6] Loading data sources...
  - HIS fee ledger: 120 indicators
  - Prescription review data: 45 indicators
  - Hospitalization indicator data: 36 indicators

[2/6] Calculating standardized indicators...
  - 201 standardized indicators total

[3/6] Correlation analysis...
  - Found 8 pairs of strongly correlated indicators
  - Found 3 lagged correlations

[4/6] Anomaly detection...
  - Threshold rules: 15 anomaly events
  - Sequence rules: 7 sequence anomalies
  - Causal rules: 4 causal chain events
  - Generated 12 anomaly groups total

[5/6] Generating anomaly story chains...
  - Generated 5 narratives

[6/6] Saving results...
  - Results saved to database

============================================================
Analysis complete!
============================================================
  Total anomaly groups: 12
  - High severity: 3
  - Medium severity: 5
  - Low severity: 4
```

### Query Anomaly Groups Example

```bash
$ python -m src.cli query --dept 内科
============================================================
Anomaly Group Query
============================================================

Found 3 anomaly groups:

【1】GRP_20240115_001
    Department: Internal Medicine
    Time: 2024-01-01 ~ 2024-01-31
    Severity: High (Score: 85.3)
    Type: Causal chain anomaly
    Description: Average cost increase accompanied by simultaneous rise in drug ratio
    Possible cause: Non-standard drug use leading to cost increase
    Involved events: 3
      - Average cost: 1250.00 (deviation 25.30%)
      - Drug ratio: 48.50% (deviation 15.20%)
      - Average hospital stay: 8.5 (deviation 10.50%)
```

### Terminal Visualization Example

```bash
$ python -m src.cli visualize
============================================================
Quality Indicator Correlation Anomaly Visualization
============================================================

[Severity Levels]
  ■ High (≥70)
  ■ Medium (40-69)
  ■ Low (<40)

[Anomaly Group List (Top 10)]
------------------------------------------------------------

1. GRP_20240115_001
   Department: Internal Medicine | Time: 2024-01-15
   Severity: ■ High (Score: 85.3)
   Description: Average cost increase accompanied by simultaneous rise in drug ratio

2. GRP_20240115_002
   Department: Surgery | Time: 2024-01-15
   Severity: ■ Medium (Score: 62.1)
   Description: Surgical site infection rate and readmission rate co-occurrence anomaly
```

### Historical Comparison Example

```bash
$ python -m src.cli history --diff 2024-01-01,2024-02-01
============================================================
Anomaly Difference Comparison: 2024-01-01 vs 2024-02-01
============================================================

[Statistics Overview]
  2024-01-01: 12 anomaly groups
  2024-02-01: 15 anomaly groups
  New: 5
  Disappeared: 2
  Common: 10

[New Anomaly Groups]
  + GRP_20240201_001 | Internal Medicine | High | Average cost anomaly...
  + GRP_20240201_002 | Surgery | Medium | Surgical infection rate...

[Disappeared Anomaly Groups]
  - GRP_20240101_003 | Pediatrics | Low | Prescription timeout...

[Common Anomaly Groups (Severity Changes)]
  GRP_20240101_001: 75.2 → 85.3 (+10.1)
```

## FAQ

### Q: Can I use it without an LLM API Key?
Yes. The system has a built-in rule-based generator as fallback. When `LLM_API_KEY` is not configured, it automatically uses rules to generate narratives.

### Q: What data formats are supported?
Currently supports JSON format mock data. In production, adapters can be extended to support CSV, Excel, and direct database connections.

### Q: How to adjust the correlation coefficient threshold?
Adjust via the `--correlation-threshold` parameter or the `CORRELATION_THRESHOLD` environment variable. Recommended range: 0.5-0.9.

### Q: How to handle large datasets?
- Use `max_lag_days` parameter to limit the lagged detection window
- Use `--limit` parameter to limit query result count
- Regularly archive historical data

### Q: How is anomaly group severity calculated?
Comprehensive consideration: number of indicators in group × weight + sum of deviation magnitudes × correlation coefficient, output as High/Medium/Low.

## Quick Start

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Generate Mock Data

```bash
python data/generate_mock_data.py
```

### Run Analysis

```bash
python -m src.cli analyze --data data/sample/
```

### Query Anomalies

```bash
python -m src.cli query --dept 内科
```

### Export Report

```bash
python -m src.cli export --format csv --output results.csv
```

## Configuration

The project supports configuration via `.env` file or `config.yaml`:

```bash
cp .env.example .env
# Edit .env with your configuration
```

Main configuration items:
- `LLM_API_KEY`: LLM API key (for narrative generation, optional)
- `DB_PATH`: SQLite database path
- `CORRELATION_THRESHOLD`: Correlation coefficient filtering threshold (default 0.7)

## Project Structure

```
quality-indicator-detective-ledger/
├── README.md
├── requirements.txt
├── .gitignore
├── .env.example
├── buymeacoffee.png
├── data/
│   ├── generate_mock_data.py
│   └── sample/
├── templates/
└── src/
    └── ...
```

## Use Cases

1. **Daily Quality Control Monitoring**: Quality control staff run periodic analysis to detect indicator anomaly correlations
2. **Special Rectification Tracking**: Continuous tracking of specific departments or indicators
3. **Hospital Accreditation Preparation**: Generate anomaly ledger reports meeting accreditation requirements
4. **Data Analysis Reporting**: Present indicator correlation stories to department heads or management

## Notes

- This tool only provides analysis assistance; final judgment requires confirmation by quality control staff
- LLM narrative generation requires a valid API key; rules are used without a key
- It is recommended to regularly back up the database file
