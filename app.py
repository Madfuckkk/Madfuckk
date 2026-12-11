from flask import Flask, request
import akshare as ak
import pandas as pd
import numpy as np
import os
import time
import json

app = Flask(__name__)

def format_symbol(code):
    if code.startswith('6'): return f"sh{code}"
    elif code.startswith(('0', '3')): return f"sz{code}"
    elif code.startswith(('8', '4')): return f"bj{code}"
    return code

def zigzag(highs, lows, threshold=0.04):
    points = []
    last_pivot = None
    trend = 0
    for i in range(len(highs)):
        if pd.isna(highs[i]) or pd.isna(lows[i]): continue
        if last_pivot is None:
            last_pivot = (i, float(highs[i]), 'high')
            continue
        if trend >= 0:
            if highs[i] > last_pivot[1]:
                last_pivot = (i, float(highs[i]), 'high')
            elif lows[i] < last_pivot[1] * (1 - threshold):
                points.append(last_pivot)
                last_pivot = (i, float(lows[i]), 'low')
                trend = -1
        if trend <= 0:
            if lows[i] < last_pivot[1]:
                last_pivot = (i, float(lows[i]), 'low')
            elif highs[i] > last_pivot[1] * (1 + threshold):
                points.append(last_pivot)
                last_pivot = (i, float(highs[i]), 'high')
                trend = 1
    if last_pivot:
        points.append(last_pivot)
    return points

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>波浪分析 Pro</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.5.0/dist/echarts.min.js"></script>
    <style>
        body { font-family: -apple-system, sans-serif; padding: 15px; background: #f5f5f7; margin: 0; }
        .search-box { display: flex; margin-bottom: 15px; }
        input { flex: 1; padding: 10px; font-size: 16px; border: 1px solid #ccc; border-radius: 8px 0 0 8px; outline: none; }
        select { padding: 10px; font-size: 15px; border: 1px solid #ccc; border-left: none; outline: none; background: #fff; }
        button { padding: 10px 15px; font-size: 16px; background: #007aff; color: white; border: none; border-radius: 0 8px 8px 0; font-weight: bold; }
        .card { background: white; padding: 15px; border-radius: 12px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); margin-bottom: 15px; }
        #kline-chart { width: 100%; height: 450px; }
        table { width: 100%; border-collapse: collapse; font-size: 12px; text-align: center; }
        th, td { padding: 6px; border-bottom: 1px solid #eee; }
    </style>
</head>
<body>
    <h2 style="margin-top:0;">📈 波浪分析 Pro</h2>
    <form method="GET" class="search-box">
        <input type="text" name="code" placeholder="如 000001" value="__CODE__">
        <select name="period">
            <option value="day" __SEL_DAY__>日线</option>
            <option value="120" __SEL_120__>120分钟</option>
        </select>
        <button type="submit">分析</button>
    </form>
    __CONTENT__

    <script>
        var chartDom = document.getElementById('kline-chart');
        if (chartDom) {
            var myChart = echarts.init(chartDom);
            var chartData = __CHART_JSON__;
            var waveData = new Array(chartData.dates.length).fill(null);
            
            if (chartData.wavePoints) {
                for (var i = 0; i < chartData.wavePoints.length; i++) {
                    var idx = chartData.wavePoints[i][0]; 
                    var price = chartData.wavePoints[i][1]; 
                    if(idx < waveData.length) waveData[idx] = price;
                }
            }

            var option = {
                tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
                grid: { left: '10%', right: '10%', bottom: '15%', top: '10%' },
                xAxis: { type: 'category', data: chartData.dates, scale: true, boundaryGap: false },
                yAxis: { scale: true, splitArea: { show: true } },
                series: [
                    {
                        name: 'K线', type: 'candlestick', data: chartData.values,
                        itemStyle: { color: '#ef232a', color0: '#14b143', borderColor: '#ef232a', borderColor0: '#14b143' }
                    },
                    {
                        name: '波浪连线', type: 'line', data: waveData,
                        connectNulls: true, smooth: true,
                        lineStyle: { width: 2, color: '#ff9800' }, itemStyle: { color: '#ff9800' }
                    }
                ]
            };
            myChart.setOption(option);
            window.addEventListener('resize', function() { myChart.resize(); });
        }
    </script>
</body>
</html>
"""

@app.route('/')
def home():
    code = request.args.get('code', '000001')
    period = request.args.get('period', 'day')
    
    try:
        time.sleep(1.5)
        
        if period == '120':
            df = ak.stock_zh_a_hist_min_em(symbol=code, period="120", adjust="qfq")
            df = df.rename(columns={'时间': '日期', '开盘': '开盘', '收盘': '收盘', '最高': '最高', '最低': '最低'})
            df = df.tail(120)
        else:
            symbol_tx = format_symbol(code)
            df = ak.stock_zh_a_hist_tx(symbol=symbol_tx, start_date="20230101")
            df = df.rename(columns={'date': '日期', 'open': '开盘', 'close': '收盘', 'high': '最高', 'low': '最低'})
            df = df.tail(120)

        if df.empty:
            raise ValueError("未获取到数据")

        df['日期'] = pd.to_datetime(df['日期'])
        df['日期'] = df['日期'].dt.strftime('%m-%d %H:%M' if period=='120' else '%Y-%m-%d')
        
        # 彻底清除空值，防止画图报错
        for col in ['开盘', '收盘', '最高', '最低']:
            df[col] = pd.to_numeric(df[col], errors='coerce')
        df = df.dropna(subset=['开盘', '收盘', '最高', '最低'])

        highs = df['最高'].values
        lows = df['最低'].values
        pivots = zigzag(highs, lows, threshold=0.04) 
        
        wave_points = [[p[0], p[1]] for p in pivots if p[0] < len(df)]
        dates = df['日期'].tolist()
        k_data = df[['开盘', '收盘', '最低', '最高']].astype(float).values.tolist()
        
        chart_json = json.dumps({"dates": dates, "values": k_data, "wavePoints": wave_points})

        content = f"""
        <div class="card">
            <div id="kline-chart"></div>
            <p style="font-size:12px; color:#888; text-align:center; margin-bottom:0;">
                🔴 阳线 / 🟢 阴线 &nbsp;|&nbsp; 🟠 橘色实线为自动识别的波浪结构
            </p>
        </div>
        <div class="card">
            <h3>📋 最近数据</h3>
            {df.tail(5)[['日期', '开盘', '收盘', '最高', '最低']].to_html(index=False)}
        </div>
        """
        
        html = HTML_TEMPLATE.replace("__CODE__", code).replace("__CONTENT__", content).replace("__CHART_JSON__", chart_json)
        html = html.replace("__SEL_DAY__", "selected" if period=='day' else "").replace("__SEL_120__", "selected" if period=='120' else "")
        return html

    except Exception as e:
        err_msg = f"<div class='card'><h3>分析失败</h3><p>{str(e)}</p><p style='font-size:12px;color:#888;'>可能是数据源网络波动，请稍后重试。</p></div>"
        html = HTML_TEMPLATE.replace("__CODE__", code).replace("__CONTENT__", err_msg).replace("__CHART_JSON__", "null")
        html = html.replace("__SEL_DAY__", "selected" if period=='day' else "").replace("__SEL_120__", "selected" if period=='120' else "")
        return html

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)
