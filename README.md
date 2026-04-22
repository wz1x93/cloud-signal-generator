# 每日量化信号

![CI](https://github.com/<YOUR_USERNAME>/<YOUR_REPO>/actions/workflows/daily_job.yml/badge.svg)

本项目是一个云端量化信号生成器，利用 GitHub Actions 每天自动生成交易信号。

## 功能特性

- 自动获取股票数据（使用 Baostock API）
- 多因子选股策略（动量、低波动、质量因子）
- 自动止损检测
- 市场择时信号
- 信号历史记录

## 当前持仓

（自动更新）

## 今日信号

（自动更新）

## 信号历史

查看 [signal_history.csv](./output/signal_history.csv)

## 技术栈

- Python 3.11
- Baostock（数据源）
- Pandas（数据处理）
- NumPy（计算）
- GitHub Actions（自动化）

## 部署指南

### 1. 创建 GitHub 仓库

```bash
# 在 GitHub 上创建新仓库
# 建议命名为: cloud-signal-generator
```

### 2. 克隆并配置

```bash
git clone https://github.com/<YOUR_USERNAME>/<YOUR_REPO>.git
cd <YOUR_REPO>
```

### 3. 修改配置

编辑 `main.py` 中的默认股票列表：

```python
DEFAULT_STOCKS = [
    'sh.600000', 'sh.600519', ...
]
```

### 4. 推送代码

```bash
git add .
git commit -m "Initial commit"
git push origin main
```

### 5. 触发 Actions

- 等待定时任务触发（每天 UTC 0点 = 北京时间 8点）
- 或手动触发：在 Actions 页面点击 "Run workflow"

### 6. 查看结果

在仓库的 README.md 中查看今日信号

## 自定义

### 修改策略参数

编辑 `main.py` 中的参数：

```python
generator = SignalGenerator(params={
    'max_hold': 5,       # 最大持仓数
    'stop_loss_single': 0.08,  # 单股止损线
    'weights': {...}      # 因子权重
})
```

### 修改触发时间

编辑 `.github/workflows/daily_job.yml`：

```yaml
schedule:
  - cron: '0 0 * * *'  # 每天 UTC 0点
```

## 风险提示

- 本项目生成的信号仅供研究参考
- 不构成投资建议
- 实盘交易需谨慎

---

*本项目由 GitHub Actions 自动运行*