# Weekly Trend Map

A Python tool for analyzing and visualizing market trends across multiple assets (forex, commodities, crypto) using technical indicators.

## Features

- Fetches weekly price data for a configurable list of assets
- Calculates key technical indicators:
  - EMA50 and EMA200
  - RSI(14)
  - MACD(12,26,9)
  - ATR(14)
- Determines trend direction (Uptrend/Downtrend/Neutral)
- Calculates a strength score (0-10) based on multiple factors
- Outputs results to CSV and console
- Includes error handling and retry logic for data fetching

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/Weekly-Trend-Map.git
   cd Weekly-Trend-Map
   ```

2. Create and activate a virtual environment:
   ```bash
   # Windows
   python -m venv venv
   .\venv\Scripts\activate
   
   # macOS/Linux
   python3 -m venv venv
   source venv/bin/activate
   ```

3. Install the required packages:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

1. Configure the assets you want to analyze by editing the `TICKERS` list in `weekly_trend_map.py`
2. Run the script:
   ```bash
   python weekly_trend_map.py
   ```
3. View the results in the console or in the generated `trend_map_weekly.csv` file

## Configuration

You can customize the following parameters in the script:
- `TICKERS`: List of asset tickers to analyze
- `HISTORY_WEEKS`: Number of weeks of historical data to fetch
- `OUTPUT_FILE`: Name of the output CSV file

## Scheduling

To run the script weekly (e.g., every Sunday at 6 PM):

### Windows (Task Scheduler)
1. Open Task Scheduler
2. Create a new Basic Task
3. Set trigger to "Weekly" and select Sunday
4. Set start time to 18:00 (6 PM)
5. Action: "Start a program"
6. Program/script: `python`
7. Add arguments: `C:\path\to\weekly_trend_map.py`
8. Start in: `C:\path\to\Weekly-Trend-Map`

### Linux/macOS (Cron)
Add this line to your crontab (`crontab -e`):
```
0 18 * * 0 cd /path/to/Weekly-Trend-Map && python weekly_trend_map.py >> trend_map_cron.log 2>&1
```

## Dependencies

- Python 3.7+
- pandas
- numpy
- yfinance
- tabulate

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
