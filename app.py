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
    """ZigZag摆动点识别，threshold为灵敏度"""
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

def get_wave_labels():
    return ["起点", "浪1", "浪2", "浪3", "浪4", "浪5", "浪A", "浪B", "浪C"]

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
        .search-box { display: flex; margin-bottom: 10px; flex-wrap: wrap; gap: 5px; }
        .input-group { display: flex; flex: 1; min-width: 150px; }
        input { flex: 1; padding: 10px; font-size: 16px; border: 1px solid #ccc; border-radius: 8px 0 0 8px; outline: none; width: 100%; }
        select { padding: 10px; font-size: 14px; border: 1px solid #ccc; border-left: none; outline: none; background: #fff; }
        button { padding: 10px 15px; font-size: 16px; background: #007aff; color: white; border: none; border-radius: 0 8px 8px 0; font-weight: bold; cursor: pointer; }
        .card { background: white; padding: 15px; border-radius: 12px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); margin-bottom: 15px; }
        #kline-chart { width: 100%; height: 450px; }
        table { width: 100%; border-collapse: collapse; font-size: 12px; text-align: center; }
        th, td { padding: 6px; border-bottom: 1px solid #eee; }
    </style>
</head>
<body>
    <h2 style="margin-top:0;">📈 波浪分析 Pro</h2>
    
    <form method="GET">
        <div class="search-box">
            <div class="input-group">
                <input type="text" name="code" placeholder="股票代码" value="__CODE__">
                <button type="submit">分析</button>
            </div>
        </div>
        <div class="search-box">
            <select name="period" style="flex:1; border:1px solid #ccc; border-radius:8px;">
                <option value="day" __SEL_DAY__>日线</option>
                <option value="120" __SEL_120__>120分钟</option>
            </select>
            <select name="zigzag" style="flex:1; border:1px solid #ccc; border-radius:8px;">
                <option value="0.02" __SEL_Z2__>ZigZag 2% (抓小浪)</option>
                <option value="0.04" __SEL_Z4__>ZigZag 4% (标准)</option>
                <option value="0.08" __SEL_Z8__>ZigZag 8% (抓大浪)</option>
            </select>
        </div>
    </form>

    __CONTENT__

    <script>
        var chartDom = document.getElementById('kline-chart');
        if (chartDom) {
            var myChart = echarts.init(chartDom);
            var chartData = __CHART_JSON__;
            var waveData = new Array(chartData.dates.length).fill(null);
            var markPointData = [];
            var markLineData = [];

            if (chartData.wavePoints) {
                for (var i = 0; i < chartData.wavePoints.length; i++) {
                    var idx = chartData.wavePoints[i][0]; 
                    var price = chartData.wavePoints[i][1]; 
                    var label = chartData.wavePoints[i][2]; 
                    
                    if(idx < waveData.length) {
                        waveData[idx] = price;
                        if (label !== "") {
                            var color = '#d32f2f';
                            if (label === '起点') color = '#007aff';
                            else if (label.includes('A') || label.includes('B') || label.includes('C')) color = '#14b143';
                            
                            markPointData.push({
                                coord: [idx, price],
                                value: label,
                                itemStyle: { color: color },
                                label: { color: '#fff', fontWeight: 'bold', fontSize: 11 }
                            });
                        }
                    }
                }
            }

            if (chartData.fibLevels) {
                for (var key in chartData.fibLevels) {
                    var val = chartData.fibLevels[key];
                    markLineData.push({
                        yAxis: val,
                        label: { formatter: key + ': {c}', position: 'end', color: '#007aff', fontWeight: 'bold', backgroundColor: '#fff', padding: [2, 4] },
                        lineStyle: { color: '#007aff', type: 'dashed', width: 1 }
                    });
                }
            }

            var option = {
                tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
                grid: { left: '10%', right: '15%', bottom: '15%', top: '15%' },
                xAxis: { type: 'category', data: chartData.dates, scale: true, boundaryGap: false },
                yAxis: { scale: true, splitArea: { show: true } },
                series: [
                    { name: 'K线', type: 'candlestick', data: chartData.values, itemStyle: { color: '#ef232a', color0: '#14b143', borderColor: '#ef232a', borderColor0: '#14b143' } },
                    {
                        name: '波浪连线', type: 'line', data: waveData, connectNulls: true, smooth: true,
                        lineStyle: { width: 2, color: '#ff9800' }, itemStyle: { color: '#ff9800' },
                        markPoint: { symbol: 'circle', symbolSize: 24, data: markPointData },
                        markLine: { symbol: 'none', data: markLineData }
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
    # 接收前端传来的 ZigZag 灵敏度参数，默认 4%
    zz_param = request.args.get('zigzag', '0.04')
    zz_threshold = float(zz_param)
    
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

        if df.empty: raise ValueError("未获取到数据")

        df['日期'] = pd.to_datetime(df['日期'])
        df['日期'] = df['日期'].dt.strftime('%m-%d %H:%M' if period=='120' else '%Y-%m-%d')
        
        for col in ['开盘', '收盘', '最高', '最低']:
            df[col] = pd.to_numeric(df[col], errors='coerce')
        df = df.dropna(subset=['开盘', '收盘', '最高', '最低'])

        highs = df['最高'].values
        lows = df['最低'].values
        
        # 结合前端传来的阈值，计算 ZigZag 拐点
        pivots = zigzag(highs, lows, threshold=zz_threshold) 

        wave_labels = get_wave_labels()
        wave_points = []
        num_points = len(pivots)
        
        # 从 ZigZag 找出的拐点里，取最近 9 个来数浪
        if num_points > 0:
            start_idx = max(0, num_points - 9) 
            for i, p in enumerate(pivots):
                if p[0] < len(df):
                    label = ""
                    if i >= start_idx:
                        label_index = i - start_idx 
                        if 0 <= label_index < len(wave_labels):
                            label = wave_labels[label_index]
                    wave_points.append([p[0], p[1], label])

        recent_df = df.tail(60)
        high_price = recent_df['最高'].max()
        low_price = recent_df['最低'].min()
        diff = high_price - low_price
        
        fib_levels = {
            "0.382": round(low_price + diff * 0.382, 2),
            "0.500": round(low_price + diff * 0.500, 2),
            "0.618": round(low_price + diff * 0.618, 2)
        }

        dates = df['日期'].tolist()
        k_data = df[['开盘', '收盘', '最低', '最高']].astype(float).values.tolist()
        
        chart_json = json.dumps({"dates": dates, "values": k_data, "wavePoints": wave_points, "fibLevels": fib_levels})

        content = f"""
        <div class="card">
            <div id="kline-chart"></div>
            <p style="font-size:12px; color:#888; text-align:center; margin-bottom:0;">
                🔵 起点 &nbsp;|&nbsp; 🔴 1-5浪 &nbsp;|&nbsp; 🟢 A-C浪 &nbsp;|&nbsp; 🟠 ZigZag连线
            </p>
        </div>
        <div class="card">
            <h3>📋 最近数据</h3>
            {df.tail(5)[['日期', '开盘', '收盘', '最高', '最低']].to_html(index=False)}
        </div>
        """
        
        html = HTML_TEMPLATE.replace("__CODE__", code).replace("__CONTENT__", content).replace("__CHART_JSON__", chart_json)
        html = html.replace("__SEL_DAY__", "selected" if period=='day' else "").replace("__SEL_120__", "selected" if period=='120' else "")
        
        # 控制 ZigZag 下拉菜单的选择状态
        html = html.replace("__SEL_Z2__", "selected" if zz_param=='0.02' else "")
        html = html.replace("__SEL_Z4__", "selected" if zz_param=='0.04' else "")
        html = html.replace("__SEL_Z8__", "selected" if zz_param=='0.08' else "")
        
        return html

    except Exception as e:
        err_msg = f"<div class='card'><h3>分析失败</h3><p>{str(e)}</p></div>"
        html = HTML_TEMPLATE.replace("__CODE__", code).replace("__CONTENT__", err_msg).replace("__CHART_JSON__", "null")
        return html

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)
