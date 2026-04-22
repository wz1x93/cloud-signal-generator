import pandas as pd
import numpy as np
from datetime import datetime, date


class SignalGenerator:
    def __init__(self, params=None):
        self.params = params or {}
        self.max_hold = self.params.get('max_hold', 5)
        self.rebalance_days = self.params.get('rebalance_days', 20)
        self.stop_loss_single = self.params.get('stop_loss_single', 0.08)
        self.weights = self.params.get('weights', {'momentum': 0.4, 'low_vol': 0.3, 'quality': 0.3})
        self.last_rebalance_date = None

    def generate_signal(self, data_dict, current_holdings=None, trade_date=None):
        """
        生成交易信号
        
        Args:
            data_dict: {code: df} 股票数据字典
            current_holdings: {code: quantity} 当前持仓
            trade_date: 交易日期
            
        Returns:
            signal_dict: {code: {'action': 'buy'|'sell'|'hold', 'price': float, 'shares': int}}
        """
        current_holdings = current_holdings or {}
        trade_date = trade_date or date.today().strftime('%Y-%m-%d')
        
        scores = self._scoring(data_dict)
        
        if not scores:
            return {}
        
        sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        selected = [x[0] for x in sorted_scores[:self.max_hold]]
        
        signal_dict = self._generate_signals(selected, current_holdings, data_dict)
        
        return signal_dict

    def _scoring(self, data_dict):
        """
        多因子选股打分
        """
        scores = {}
        
        for code, df in data_dict.items():
            if df is None or len(df) < 60:
                continue
            
            latest = df.iloc[-1]
            
            mom_20 = latest.get('mom_20', 0)
            if pd.isna(mom_20):
                mom_20 = 0
                
            vol_20 = latest.get('vol_20', 0.01)
            if pd.isna(vol_20) or vol_20 == 0:
                vol_20 = 0.01
                
            rsi = latest.get('rsi', 50)
            if pd.isna(rsi):
                rsi = 50
            
            momentum_score = mom_20 * 100
            
            vol_score = -vol_20 * 100
            
            quality_score = (rsi - 50) / 50
            
            total_score = (
                momentum_score * self.weights.get('momentum', 0.4) +
                vol_score * self.weights.get('low_vol', 0.3) +
                quality_score * self.weights.get('quality', 0.3)
            )
            
            if np.isfinite(total_score):
                scores[code] = total_score
        
        return scores

    def _generate_signals(self, selected, current_holdings, data_dict):
        """生成交易信号"""
        signal_dict = {}
        
        for code in current_holdings:
            if code not in selected:
                signal_dict[code] = {
                    'action': 'sell',
                    'reason': 'not_selected',
                    'price': data_dict[code].iloc[-1]['close'] if code in data_dict and data_dict[code] is not None else 0
                }
        
        for code in selected:
            if code not in current_holdings:
                df = data_dict.get(code)
                if df is not None and len(df) > 0:
                    current_price = df.iloc[-1]['close']
                    signal_dict[code] = {
                        'action': 'buy',
                        'reason': 'selected',
                        'price': current_price,
                        'shares': 0
                    }
        
        return signal_dict

    def check_stop_loss(self, data_dict, current_holdings):
        """检查止损信号"""
        signals = {}
        
        for code, qty in current_holdings.items():
            if qty <= 0:
                continue
            
            df = data_dict.get(code)
            if df is None or len(df) < 1:
                continue
            
            latest = df.iloc[-1]
            current_price = latest['close']
            avg_price = latest.get('avg_cost', current_price)
            
            if avg_price > 0:
                ret = (current_price - avg_price) / avg_price
                
                if ret < -self.stop_loss_single:
                    signals[code] = {
                        'action': 'sell',
                        'reason': 'stop_loss',
                        'price': current_price,
                        'return': ret
                    }
        
        return signals

    def get_timing_signal(self, benchmark_df):
        """
        择时信号：判断市场状态
        
        Returns:
            1: 牛市/多头
            -1: 熊市/空头
        """
        if benchmark_df is None or len(benchmark_df) < 20:
            return 1
        
        latest = benchmark_df.iloc[-1]
        mom_20 = latest.get('mom_20', 0)
        
        if pd.isna(mom_20):
            return 1
        
        return 1 if mom_20 > 0 else -1


def format_signal_markdown(signals, date_str=None):
    """将信号格式化为 Markdown 表格"""
    date_str = date_str or date.today().strftime('%Y-%m-%d')
    
    lines = [
        f"# 每日信号 - {date_str}",
        "",
        "## 交易指令",
        "",
        "| 股票代码 | 操作 | 原因 | 价格 |",
        "|---------|------|------|------|"
    ]
    
    for code, sig in signals.items():
        action_cn = {'buy': '买入', 'sell': '卖出', 'hold': '持有'}.get(sig.get('action', 'hold'), '持有')
        reason = sig.get('reason', '')
        price = sig.get('price', 0)
        if price > 0:
            lines.append(f"| {code} | {action_cn} | {reason} | {price:.2f} |")
        else:
            lines.append(f"| {code} | {action_cn} | {reason} | - |")
    
    lines.append("")
    lines.append("*此信号由云端自动生成，仅供参考*")
    
    return "\n".join(lines)


def format_signal_csv(signals, date_str=None):
    """将信号格式化为 CSV 行"""
    date_str = date_str or date.today().strftime('%Y-%m-%d')
    
    rows = []
    for code, sig in signals.items():
        row = {
            'date': date_str,
            'code': code,
            'action': sig.get('action', 'hold'),
            'reason': sig.get('reason', ''),
            'price': sig.get('price', 0),
        }
        rows.append(row)
    
    return rows