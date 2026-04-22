import baostock as bs
import pandas as pd
import numpy as np
import os
import sys
from pathlib import Path
from datetime import datetime, date, timedelta
import json

from strategy_core import SignalGenerator, format_signal_markdown, format_signal_csv


CACHE_DIR = Path('data_cache')
OUTPUT_DIR = Path('output')
BENCHMARK_CODE = 'sh.000300'
DEFAULT_STOCKS = [
    'sh.600000', 'sh.600519', 'sh.600036',
    'sz.000001', 'sz.000002', 'sz.000333',
    'sh.600030', 'sh.600900', 'sz.002594',
    'sh.601318', 'sh.601398', 'sz.000858'
]


def setup_env():
    CACHE_DIR.mkdir(exist_ok=True)
    OUTPUT_DIR.mkdir(exist_ok=True)


def login_bs():
    lg = bs.login()
    if lg.error_code != '0':
        raise ConnectionError(f"登录失败: {lg.error_msg}")


def logout_bs():
    bs.logout()


def get_date_range(days=90):
    end_date = date.today()
    start_date = end_date - timedelta(days=days)
    return start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d')


def download_stock_data(code, start_date, end_date, use_cache=True):
    cache_file = CACHE_DIR / f"{code.replace('.', '_')}.csv"
    
    if use_cache and cache_file.exists():
        try:
            df = pd.read_csv(cache_file, index_col='date', parse_dates=True)
            last_date = df.index[-1].strftime('%Y-%m-%d') if hasattr(df.index[-1], 'strftime') else str(df.index[-1])[:10]
            if last_date >= end_date:
                return df
        except Exception:
            pass
    
    login_bs()
    
    rs = bs.query_history_k_data_plus(
        code,
        "date,open,high,low,close,volume,amount",
        start_date=start_date,
        end_date=end_date,
        frequency="d",
        adjustflag="3"
    )
    
    if rs.error_code != '0':
        return None
    
    data_list = []
    while rs.next():
        data_list.append(rs.get_row_data())
    
    if not data_list:
        return None
    
    df = pd.DataFrame(data_list, columns=rs.fields)
    if df.empty:
        return None
    
    df['date'] = pd.to_datetime(df['date'])
    df.set_index('date', inplace=True)
    
    numeric_cols = ['open', 'high', 'low', 'close', 'volume', 'amount']
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    
    df = df.dropna(subset=['close'])
    
    df = calculate_factors(df)
    
    df.to_csv(cache_file)
    
    return df


def calculate_factors(df):
    """计算技术因子"""
    df = df.copy()
    
    df['returns'] = df['close'].pct_change().fillna(0)
    
    df['mom_5'] = df['close'].pct_change(5).fillna(0)
    df['mom_10'] = df['close'].pct_change(10).fillna(0)
    df['mom_20'] = df['close'].pct_change(20).fillna(0)
    df['mom_60'] = df['close'].pct_change(60).fillna(0)
    
    df['vol_5'] = df['returns'].rolling(5, min_periods=1).std().fillna(0)
    df['vol_10'] = df['returns'].rolling(10, min_periods=1).std().fillna(0)
    df['vol_20'] = df['returns'].rolling(20, min_periods=1).std().fillna(0)
    
    df['sma_5'] = df['close'].rolling(5, min_periods=1).mean()
    df['sma_10'] = df['close'].rolling(10, min_periods=1).mean()
    df['sma_20'] = df['close'].rolling(20, min_periods=1).mean()
    
    df['ema_12'] = df['close'].ewm(span=12, adjust=False, min_periods=1).mean()
    df['ema_26'] = df['close'].ewm(span=26, adjust=False, min_periods=1).mean()
    df['macd'] = df['ema_12'] - df['ema_26']
    df['signal'] = df['macd'].ewm(span=9, adjust=False, min_periods=1).mean()
    
    delta = df['close'].diff()
    gain = delta.where(delta > 0, 0).rolling(14, min_periods=1).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14, min_periods=1).mean()
    rs = gain / (loss + 1e-10)
    df['rsi'] = 100 - (100 / (1 + rs))
    
    return df


def load_current_holdings():
    holdings_file = OUTPUT_DIR / 'current_holdings.json'
    if holdings_file.exists():
        try:
            with open(holdings_file, 'r') as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_current_holdings(holdings):
    holdings_file = OUTPUT_DIR / 'current_holdings.json'
    with open(holdings_file, 'w') as f:
        json.dump(holdings, f, indent=2)


def append_signal_history(signals):
    history_file = OUTPUT_DIR / 'signal_history.csv'
    rows = format_signal_csv(signals)
    if not rows:
        return
    
    df_new = pd.DataFrame(rows)
    
    if history_file.exists():
        df_existing = pd.read_csv(history_file)
        df_combined = pd.concat([df_existing, df_new], ignore_index=True)
    else:
        df_combined = df_new
    
    df_combined.to_csv(history_file, index=False)


def generate_readme(signals, benchmark_info=None):
    date_str = date.today().strftime('%Y-%m-%d')
    
    markdown = format_signal_markdown(signals, date_str)
    
    if benchmark_info:
        markdown += "\n\n## 市场状态\n"
        markdown += f"- 基准代码: {BENCHMARK_CODE}\n"
        markdown += f"- 20日涨幅: {benchmark_info.get('mom_20', 0):.2%}\n"
        markdown += f"- 市场状态: {'牛市' if benchmark_info.get('is_bull', True) else '熊市'}\n"
    
    markdown += "\n---\n"
    markdown += f"\n*生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*"
    
    readme_file = OUTPUT_DIR / 'README.md'
    with open(readme_file, 'w', encoding='utf-8') as f:
        f.write(markdown)


def main():
    setup_env()
    
    print("="*50)
    print("云端信号生成器 v3")
    print("="*50)
    
    login_bs()
    
    start_date, end_date = get_date_range(days=90)
    print(f"数据区间: {start_date} ~ {end_date}")
    
    print(f"\n下载基准数据 {BENCHMARK_CODE}...")
    benchmark_df = download_stock_data(BENCHMARK_CODE, start_date, end_date)
    
    stocks_to_process = DEFAULT_STOCKS
    data_dict = {}
    
    print(f"\n加载 {len(stocks_to_process)} 只股票数据...")
    for i, code in enumerate(stocks_to_process):
        print(f"[{i+1}/{len(stocks_to_process)}] {code}", end='\r')
        df = download_stock_data(code, start_date, end_date)
        if df is not None and len(df) >= 60:
            data_dict[code] = df
    
    print(f"\n成功加载 {len(data_dict)} 只股票")
    
    current_holdings = load_current_holdings()
    
    generator = SignalGenerator(params={
        'max_hold': 5,
        'stop_loss_single': 0.08,
        'weights': {'momentum': 0.4, 'low_vol': 0.3, 'quality': 0.3}
    })
    
    signals = generator.generate_signal(data_dict, current_holdings)
    
    stop_loss_signals = generator.check_stop_loss(data_dict, current_holdings)
    signals.update(stop_loss_signals)
    
    timing_signal = generator.get_timing_signal(benchmark_df)
    benchmark_info = {'mom_20': 0, 'is_bull': timing_signal > 0}
    if benchmark_df is not None and len(benchmark_df) > 0:
        latest = benchmark_df.iloc[-1]
        benchmark_info = {
            'mom_20': latest.get('mom_20', 0),
            'is_bull': timing_signal > 0
        }
    
    print("\n" + "="*50)
    print("生成的信号:")
    print("="*50)
    for code, sig in signals.items():
        print(f"  {code}: {sig.get('action')} - {sig.get('reason')}")
    
    append_signal_history(signals)
    
    new_holdings = {}
    for code, sig in signals.items():
        if sig.get('action') == 'buy':
            new_holdings[code] = 1
    for code in current_holdings:
        if code not in signals or signals.get(code, {}).get('action') != 'sell':
            if code in data_dict:
                new_holdings[code] = current_holdings[code]
    
    save_current_holdings(new_holdings)
    
    generate_readme(signals, benchmark_info)
    
    print(f"\n信号已保存到 {OUTPUT_DIR}")
    
    logout_bs()
    
    print("\n完成!")


if __name__ == '__main__':
    main()