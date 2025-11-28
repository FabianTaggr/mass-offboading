# Equipment Offboarding Tool

A CLI tool for resolving equipment IDs to DDTIDs and trakker IDs, then executing offboarding calls.

## Features

- **Two-stage workflow**: Resolve IDs first, review results, then execute offboarding
- **Pluggable parsers**: Support for different Excel formats (currently: Ramirent)
- **Progress tracking**: Real-time progress bars and status updates
- **Dry-run mode**: Test offboarding without making actual API calls
- **Error handling**: Comprehensive error tracking and reporting
- **CSV export**: Review and edit resolved IDs before offboarding

## Installation

This project uses [uv](https://github.com/astral-sh/uv) for dependency management.

```bash
# Dependencies are already installed if you have the .venv directory
# Otherwise, run:
uv sync
```

## Usage

### 1. List Available Parsers

```bash
uv run python offboard.py list-parsers
```

### 2. Resolve Equipment IDs

Read your Excel file and resolve equipment IDs to DDTIDs and trakker IDs:

```bash
uv run python offboard.py resolve \
  equipment_list.xlsx \
  --output resolved.csv \
  --token YOUR_BEARER_TOKEN \
  --parser ramirent \
  --column Object
```

**Options:**
- `input_file`: Path to Excel file
- `--output, -o`: Output CSV file for resolved IDs (required)
- `--token, -t`: Bearer token for API authentication (required)
- `--parser`: Parser to use (default: ramirent)
- `--column`: Column name containing equipment IDs (default: Object)

**Output:**
- CSV file with columns: `equipment_id`, `ddtid`, `trakker_id`, `status`, `error`
- Summary table showing success/failure counts

### 3. Review Results

Open the output CSV file and:
- Verify resolved DDTIDs and trakker IDs
- Remove any rows you don't want to offboard
- Fix any errors if needed

### 4. Execute Offboarding (Dry Run)

Test the offboarding process without making actual API calls:

```bash
uv run python offboard.py execute \
  resolved.csv \
  --token YOUR_BEARER_TOKEN \
  --dry-run
```59.30791768153567, 18.02774466351775

### 5. Execute Offboarding (Real)

Execute the actual offboarding calls:

```bash
uv run python offboard.py execute \
  resolved.csv \
  --token YOUR_BEARER_TOKEN \
  --reason damaged \
  --latitude 0 \
  --longitude 0 \
  --log-file offboard_results.csv
```

**Options:**
- `input_file`: Path to resolved CSV file
- `--token, -t`: Bearer token for API authentication (required)
- `--reason`: Offboarding reason - e.g., damaged, lost, stolen (required)
- `--dry-run`: Simulate offboarding without actual API calls
- `--latitude`: Location latitude (optional, defaults to 0)
- `--longitude`: Location longitude (optional, defaults to 0)
- `--update-position`: Update initial position (flag, defaults to false, auto-enabled if both coordinates provided)
- `--log-file`: Save detailed results to CSV file

## Excel Format

### Ramirent Parser

Expects an Excel file with the following columns:

| Column | Required | Description |
|--------|----------|-------------|
| Object | Yes | Equipment number/ID |
| Location | No | Equipment location |
| Make | No | Equipment manufacturer |
| Model | No | Equipment model |
| EQ-status | No | Equipment status |

Other columns are ignored.

## Adding Custom Parsers

To add support for a different Excel format:

1. Create a new parser class in `parsers.py`:

```python
class MyCustomParser(EquipmentParser):
    def parse(self, file_path: Path) -> List[str]:
        # Your parsing logic here
        df = pd.read_excel(file_path)
        # Extract equipment IDs
        return equipment_ids

    def get_name(self) -> str:
        return "mycustom"
```

2. Register the parser:

```python
PARSERS = {
    'ramirent': RamirentParser,
    'mycustom': MyCustomParser,  # Add your parser
}
```

3. Use it:

```bash
uv run python offboard.py resolve input.xlsx -o output.csv --parser mycustom --api-url ...
```

## API Configuration

Update the base URLs in `offboard.py` (lines 30-36):

```python
# API Configuration
API_RESOLVE_BASE_URL = "https://api.trakk.se"  # Base URL for resolution API
API_RESOLVE_PATH = "/api/v1/trakkers/equipment"

API_OFFBOARD_BASE_URL = "https://your-offboard-api.com"  # Base URL for offboarding API
API_OFFBOARD_PATH = "/decommission"
```

**Note:** The resolve and offboard APIs can have different base URLs.

### Resolution API

The tool uses the following endpoint to resolve equipment IDs:

- **Endpoint**: `GET /api/v1/trakkers/equipment/{equipmentNumber}`
- **Authentication**: Bearer token
- **Response**:
```json
{
  "EquipmentNumber": "string",
  "Make": "string",
  "Model": "string",
  "Description": "string",
  "TrakkerId": 0,
  "IsActive": true,
  "GlobalDeviceId": "string",
  "Type": "Undefined"
}
```

The tool extracts:
- `GlobalDeviceId` → `ddtid`
- `TrakkerId` → `trakker_id`

### Offboarding API

The tool uses the following endpoint for offboarding:

- **Endpoint**: `POST /commission`
- **Authentication**: Bearer token
- **Content-Type**: multipart/form-data
- **Form fields**:
  - `DeviceId`: DDTID (GlobalDeviceId)
  - `TrakkerId`: trakker ID
  - `Reason`: Offboarding reason (e.g., "damaged")
  - `Location.Latitude`: GPS latitude
  - `Location.Longitude`: GPS longitude
  - `Location.UpdateInitialPosition`: true/false
  - `Photo`: (optional, empty by default)

## Example Workflow

```bash

# 4. Test with dry run
uv run python offboard.py execute equipment.csv \
  --token YOUR_BEARER_TOKEN \
  --dry-run

# 5. Execute for real
uv run python offboard.py execute equipment.csv \
  --token YOUR_BEARER_TOKEN \
  --reason damaged \
  --latitude 59.911491 \
  --longitude 10.757933 \
  --log-file results.csv
```

## Error Handling

The tool handles errors gracefully:

- **Resolution failures**: Logged with error message, marked as failed in CSV
- **API timeouts**: 10-second timeout per request
- **Invalid files**: Clear error messages with available columns
- **Network errors**: Caught and logged without stopping the entire process

Failed items are tracked in the output CSV with status and error columns.

## Development

```bash
# Install dependencies
uv sync

# Run with Python directly
python offboard.py --help

# Or use uv run
uv run python offboard.py --help
```

## License

[Add your license here]
