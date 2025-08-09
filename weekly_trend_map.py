#!/usr/bin/env python3
"""
Weekly Trend Map - A tool to analyze and visualize market trends across multiple assets.

This script fetches weekly price data for a configurable list of assets, computes technical
indicators, determines trend direction, and generates a strength score for each asset.
Results are saved to a CSV file and displayed in a formatted table.

Author: Assistant
Date: 2025-08-09
"""

import logging
import pandas as pd
import numpy as np
import yfinance as yf
import time
import sys
from datetime import datetime
from tabulate import tabulate
from typing import Dict, List, Tuple, Optional
import os

# =====================
# CONFIGURATION
# =====================
# List of tickers to analyze (forex, commodities, crypto)
TICKERS = [
    # Forex
    "EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X", "USDCAD=X",
    "USDCHF=X", "NZDUSD=X", "EURGBP=X", "EURJPY=X", "GBPJPY=X",
    # Commodities
    "GC=F",  # Gold
    "SI=F",  # Silver
    "CL=F",  # Crude Oil
    "NG=F",  # Natural Gas
    # Crypto
    "BTC-USD", "ETH-USD", "SOL-USD", "XRP-USD", "ADA-USD"
]

# Number of weeks of historical data to fetch
HISTORY_WEEKS = 104  # ~2 years of weekly data

# Output file
OUTPUT_FILE = "trend_map_weekly.csv"

# =====================
# SETUP LOGGING
# =====================
# Clear any existing handlers
for handler in logging.root.handlers[:]:
    logging.root.removeHandler(handler)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(name)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("trend_map.log", mode='w')
    ]
)
logger = logging.getLogger(__name__)

# Set yfinance logger to only show errors
yfinance_logger = logging.getLogger('yfinance')
yfinance_logger.setLevel(logging.ERROR)

# Set urllib3 logger to only show errors
urllib3_logger = logging.getLogger('urllib3')
urllib3_logger.setLevel(logging.ERROR)

# =====================
# INDICATOR FUNCTIONS
# =====================
def calculate_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate all required technical indicators on the DataFrame.
    
    Args:
        df: DataFrame with OHLCV data
        
    Returns:
        DataFrame with added indicator columns
    """
    try:
        logger.info("Starting indicator calculations...")
        df = df.copy()
        
        # Ensure we have enough data
        if len(df) < 200:
            logger.warning(f"Insufficient data points ({len(df)}) for reliable indicator calculation")
        
        # Calculate EMAs
        logger.debug("Calculating EMAs...")
        df['ema50'] = df['Close'].ewm(span=50, adjust=False, min_periods=1).mean()
        df['ema200'] = df['Close'].ewm(span=200, adjust=False, min_periods=1).mean()
        
        # Calculate RSI
        logger.debug("Calculating RSI...")
        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14, min_periods=1).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14, min_periods=1).mean()
        rs = gain / loss
        df['rsi14'] = 100 - (100 / (1 + rs))
        
        # Calculate MACD
        logger.debug("Calculating MACD...")
        exp1 = df['Close'].ewm(span=12, adjust=False, min_periods=1).mean()
        exp2 = df['Close'].ewm(span=26, adjust=False, min_periods=1).mean()
        df['macd'] = exp1 - exp2
        df['macd_signal'] = df['macd'].ewm(span=9, adjust=False, min_periods=1).mean()
        df['macd_hist'] = df['macd'] - df['macd_signal']
        
        # Calculate ATR
        logger.debug("Calculating ATR...")
        high_low = df['High'] - df['Low']
        high_close = np.abs(df['High'] - df['Close'].shift())
        low_close = np.abs(df['Low'] - df['Close'].shift())
        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = np.max(ranges, axis=1)
        df['atr14'] = true_range.rolling(window=14, min_periods=1).mean()
        
        # Calculate percentage from EMA50 with error handling
        logger.debug("Calculating percentage from EMA50...")
        with np.errstate(divide='ignore', invalid='ignore'):
            df['pct_from_ema50'] = np.where(
                (df['ema50'] > 0) & (df['ema50'].notna()),  # Only calculate if ema50 is valid and not NaN
                ((df['Close'] - df['ema50']) / df['ema50']) * 100,
                np.nan  # Return NaN if ema50 is zero, negative, or NaN
            )
        
        logger.info("Indicator calculations completed successfully")
        return df
        
    except Exception as e:
        logger.error(f"Error in calculate_indicators: {str(e)}")
        logger.exception("Detailed error:")
        raise

def determine_trend(row: pd.Series) -> Tuple[str, int, str]:
    """
    Determine the trend direction and calculate strength score.
    
    Args:
        row: DataFrame row with indicator values
        
    Returns:
        Tuple of (direction, score, notes)
    """
    if pd.isna(row['ema50']) or pd.isna(row['ema200']) or pd.isna(row['rsi14']):
        return "Neutral", 0, "Insufficient data"
    
    direction = "Neutral"
    score = 0
    notes = []
    
    # Uptrend conditions
    if (row['Close'] > row['ema50'] and 
        row['ema50'] > row['ema200'] and 
        row['rsi14'] > 55):
        direction = "Uptrend"
        score = 5
        
        # Additional score factors for uptrend
        if row['pct_from_ema50'] > 10:
            score += 1
            notes.append("Price > 10% above EMA50")
        if row['macd_hist'] > 0 and row['macd_hist'] > row['macd_hist'].shift(1):
            score += 1
            notes.append("MACD histogram increasing")
        if not pd.isna(row['atr14']) and row['atr14'] > row['atr14'].shift(1):
            score += 1
            notes.append("ATR increasing")
            
    # Downtrend conditions
    elif (row['Close'] < row['ema50'] and 
          row['ema50'] < row['ema200'] and 
          row['rsi14'] < 45):
        direction = "Downtrend"
        score = 5
        
        # Additional score factors for downtrend
        if row['pct_from_ema50'] < -10:
            score += 1
            notes.append("Price > 10% below EMA50")
        if row['macd_hist'] < 0 and row['macd_hist'] < row['macd_hist'].shift(1):
            score += 1
            notes.append("MACD histogram decreasing")
        if not pd.isna(row['atr14']) and row['atr14'] > row['atr14'].shift(1):
            score += 1
            notes.append("ATR increasing")
    
    # Cap score at 10
    score = min(score, 10)
    
    return direction, score, ", ".join(notes) if notes else ""

# =====================
# DATA FETCHING
# =====================
def fetch_weekly_data(ticker: str, weeks: int = HISTORY_WEEKS) -> Optional[pd.DataFrame]:
    """
    Fetch weekly price data for a given ticker.
    
    Args:
        ticker: Ticker symbol
        weeks: Number of weeks of historical data to fetch
        
    Returns:
        DataFrame with OHLCV data or None if fetch fails
    """
    try:
        logger.info(f"\n{'='*50}")
        logger.info(f"Fetching data for {ticker}")
        logger.info(f"{'='*50}")
        
        # Calculate start date based on number of weeks (add buffer for weekends/holidays)
        end_date = datetime.now()
        start_date = end_date - pd.DateOffset(weeks=weeks * 1.2)  # Add 20% buffer
        
        logger.info(f"Date range: {start_date.date()} to {end_date.date()}")
        logger.info(f"Ticker: {ticker}")
        
        # Try different download methods if the first one fails
        methods = [
            {'interval': '1wk', 'period': None},  # Weekly data with date range
            {'interval': '1d', 'period': None},   # Daily data with date range
            {'interval': '1d', 'period': '2y'},   # Daily data with period
            {'interval': '1wk', 'period': '2y'},  # Weekly data with period
        ]
        
        for method_idx, method in enumerate(methods, 1):
            logger.info(f"\nTrying method {method_idx}/4: interval={method['interval']}, period={method['period']}")
            
            for attempt in range(3):  # 3 attempts per method
                try:
                    # Download data
                    kwargs = {
                        'tickers': ticker,
                        'interval': method['interval'],
                        'progress': False,
                        'show_errors': True,
                        'threads': False
                    }
                    
                    if method['period']:
                        kwargs['period'] = method['period']
                    else:
                        kwargs['start'] = start_date
                        kwargs['end'] = end_date
                    
                    # Download the data
                    df = yf.download(**kwargs)
                    
                    if df is None or df.empty:
                        logger.warning(f"Attempt {attempt + 1}/3: No data returned")
                        time.sleep(2)  # Wait before retry
                        continue
                    
                    # Ensure we have all required columns
                    required_columns = ['Open', 'High', 'Low', 'Close', 'Volume']
                    if not all(col in df.columns for col in required_columns):
                        missing = [col for col in required_columns if col not in df.columns]
                        logger.warning(f"Missing required columns {missing}")
                        time.sleep(2)
                        continue
                    
                    # If we have data, process it
                    if not df.empty:
                        logger.info(f"Successfully retrieved {len(df)} rows of data")
                        logger.info(f"Date range in data: {df.index[0].date()} to {df.index[-1].date()}")
                        
                        # Convert to weekly if we got daily data
                        if method['interval'] == '1d':
                            logger.info("Resampling daily data to weekly")
                            df_weekly = df.resample('W-FRI').agg({
                                'Open': 'first',
                                'High': 'max',
                                'Low': 'min',
                                'Close': 'last',
                                'Volume': 'sum',
                                'Adj Close': 'last'
                            })
                            df_weekly = df_weekly.dropna()
                            logger.info(f"After resampling: {len(df_weekly)} weekly rows")
                            return df_weekly
                        
                        return df
                    
                except Exception as e:
                    logger.warning(f"Attempt {attempt + 1}/3 failed: {str(e)}")
                    time.sleep(2)  # Wait before retry
                    continue
        
        # If we get here, all methods failed
        logger.error(f"All data fetch methods failed for {ticker}")
        return None
                
    except Exception as e:
        logger.error(f"Unexpected error fetching data for {ticker}: {str(e)}")
        logger.exception("Detailed error:")
        return None

# =====================
# MAIN PROCESSING
# =====================
def generate_trend_map() -> pd.DataFrame:
    """
    Generate the weekly trend map for all configured tickers.
    
    Returns:
        DataFrame with trend analysis results
    """
    results = []
    
    for ticker in TICKERS:
        logger.info(f"Processing {ticker}...")
        
        # Fetch data
        df = fetch_weekly_data(ticker)
        if df is None or df.empty:
            logger.warning(f"Skipping {ticker} due to fetch error")
            continue
            
        # Calculate indicators
        df = calculate_indicators(df)
        
        # Get the latest bar
        latest = df.iloc[-1].copy()
        
        # Determine trend and score
        direction, score, notes = determine_trend(latest)
        
        # Prepare result
        result = {
            'symbol': ticker.replace('=X', '').replace('-', ''),
            'ticker': ticker,
            'as_of': latest.name.strftime('%Y-%m-%d'),
            'direction': direction,
            'score': score,
            'close': round(latest['Close'], 4),
            'ema50': round(latest['ema50'], 4) if not pd.isna(latest['ema50']) else None,
            'ema200': round(latest['ema200'], 4) if not pd.isna(latest['ema200']) else None,
            'rsi14': round(latest['rsi14'], 2) if not pd.isna(latest['rsi14']) else None,
            'macd_hist': round(latest['macd_hist'], 4) if not pd.isna(latest['macd_hist']) else None,
            'atr14': round(latest['atr14'], 4) if not pd.isna(latest['atr14']) else None,
            'pct_from_ema50': round(latest['pct_from_ema50'], 2) if not pd.isna(latest['pct_from_ema50']) else None,
            'notes': notes
        }
        
        results.append(result)
    
    return pd.DataFrame(results)

# =====================
# OUTPUT FUNCTIONS
# =====================
def save_to_csv(df: pd.DataFrame, filename: str) -> None:
    """Save results to CSV file."""
    try:
        df.to_csv(filename, index=False)
        logger.info(f"Results saved to {filename}")
    except Exception as e:
        logger.error(f"Error saving to {filename}: {str(e)}")

def print_table(df: pd.DataFrame) -> None:
    """Print results in a formatted table."""
    if df.empty:
        print("No data to display")
        return
        
    # Format columns for better display
    display_df = df.copy()
    display_df['close'] = display_df['close'].apply(lambda x: f"{x:,.4f}")
    display_df['ema50'] = display_df['ema50'].apply(lambda x: f"{x:,.4f}" if pd.notna(x) else "N/A")
    display_df['ema200'] = display_df['ema200'].apply(lambda x: f"{x:,.4f}" if pd.notna(x) else "N/A")
    display_df['rsi14'] = display_df['rsi14'].apply(lambda x: f"{x:.2f}" if pd.notna(x) else "N/A")
    display_df['macd_hist'] = display_df['macd_hist'].apply(lambda x: f"{x:.4f}" if pd.notna(x) else "N/A")
    display_df['atr14'] = display_df['atr14'].apply(lambda x: f"{x:.4f}" if pd.notna(x) else "N/A")
    display_df['pct_from_ema50'] = display_df['pct_from_ema50'].apply(lambda x: f"{x:.2f}%" if pd.notna(x) else "N/A")
    
    # Select and order columns
    display_columns = [
        'symbol', 'direction', 'score', 'close', 'ema50', 'ema200', 
        'rsi14', 'macd_hist', 'atr14', 'pct_from_ema50', 'notes'
    ]
    
    print("\n" + "="*120)
    print(f"WEEKLY TREND MAP - Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*120)
    print(tabulate(display_df[display_columns], headers='keys', tablefmt='grid', showindex=False))
    print("="*120 + "\n")

# =====================
# VALIDATION
# =====================
def run_sanity_check() -> bool:
    """Run basic validation checks on the data and indicators."""
    logger.info("Running sanity checks...")
    all_checks_passed = True
    
    for ticker in TICKERS[:3]:  # Test with first 3 tickers
        try:
            df = fetch_weekly_data(ticker, weeks=52)
            if df is None or df.empty:
                logger.warning(f"Sanity check failed for {ticker}: No data")
                all_checks_passed = False
                continue
                
            df = calculate_indicators(df)
            
            # Check for NaNs in the last row
            last_row = df.iloc[-1]
            for col in ['ema50', 'ema200', 'rsi14', 'macd_hist', 'atr14']:
                if pd.isna(last_row[col]):
                    logger.warning(f"Sanity check failed for {ticker}: {col} is NaN in last row")
                    all_checks_passed = False
                    
            logger.info(f"Sanity check passed for {ticker}")
            
        except Exception as e:
            logger.error(f"Sanity check error for {ticker}: {str(e)}")
            all_checks_passed = False
    
    return all_checks_passed

# =====================
# MAIN EXECUTION
# =====================
if __name__ == "__main__":
    print("\n" + "="*50)
    print("WEEKLY TREND MAP GENERATOR")
    print("="*50)
    
    # Run sanity checks
    if not run_sanity_check():
        logger.warning("Some sanity checks failed. Results may be incomplete.")
    
    # Generate trend map
    logger.info("Generating weekly trend map...")
    results_df = generate_trend_map()
    
    if results_df.empty:
        logger.error("No data available to generate trend map")
    else:
        # Save to CSV
        save_to_csv(results_df, OUTPUT_FILE)
        
        # Print results
        print_table(results_df)
        
        print("\n" + "="*50)
        print("ANALYSIS COMPLETE")
        print("="*50)
        print(f"Results saved to: {os.path.abspath(OUTPUT_FILE)}")
        print(f"Log file: {os.path.abspath('trend_map.log')}")
        print("="*50 + "\n")
