from flask import Flask, request
import akshare as ak
import pandas as pd
import os

app = Flask(__name__)

# 简单的网页模板（包含了搜索框和分析结果）
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>波浪分析软件</title>
    <style>
        body { font-family: -apple-system, sans-serif; padding: 20px; background: #f5f5f7; }
        .search-box { display: flex; margin-bottom: 20px; }
        input { flex: 1; padding: 10px; font-size: 16px; border: 1px solid #ccc; border-radius: 8px 0 0 8px; }
        button { padding: 10px 20px; font-size: 16px; background: #007aff; color: white; border: none; border-radius: 0 8px 8px 0; }
        .card { background: white; padding: 20px; border-radius: 12px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); margin-bottom: 20px; }
        h3 { margin-top: 0; color: #333; }
        .highlight { color: #d32f2f; font-weight: bold; }
        table { width: 100%; border-collapse: collapse; font-size: 12px; margin-top: 10px; }
        th, td { padding: 8px; border-bottom: 1px solid #eee; text-align: left; }
    </style>
</head>
<body>
    <h2>📈 波浪波段分析</h2>
    <form method="GET" class="search-box">
        <input type="text" name="code" placeholder="输入股票代码，如 000001" value="{code}">
        <button type="submit">分析</button>
    </form>
    
    {content}
</body>
</html>
"""

@app.route('/')
def home():
    # 获取用户输入的股票代码，如果没有输入，默认看平安银行
    code = request.args.get('code', '000001')
    
    try:
        # 获取过去 1 年的前复权日线数据
        df = ak.stock_zh_a_hist_em(symbol=code, period="daily", start_date="20230101", adjust="qfq")
        
        if df.empty:
            return HTML_TEMPLATE.format(code=code, content="<div class='card'>没有找到该股票的数据，请检查代码是否正确。</div>")
            
        # --- 简单的波段分析逻辑 ---
        # 找最近 60 天的最高点和最低点（用来模拟波浪的顶和底）
        recent_df = df.tail(60)
        highest_price = recent_df['最高'].max()
        lowest_price = recent_df['最低'].min()
        
        # 简单的斐波那契回撤位计算（波浪理论常用）
        diff = highest_price - lowest_price
        fib_382 = lowest_price + diff * 0.382
        fib_500 = lowest_price + diff * 0.5
        fib_618 = lowest_price + diff * 0.618
        
        # 最新的价格
        latest_close = df.iloc[-1]['收盘']
        latest_date = df.iloc[-1]['日期']
        
        # 拼装要在网页上显示的 HTML 内容
        content = f"""
        <div class="card">
            <h3>股票: {code} | 最新收盘: {latest_close} ({latest_date})</h3>
            <p>近60天最高价: <span class="highlight">{highest_price}</span>，最低价: <span class="highlight">{lowest_price}</span></p>
            <hr>
            <h3>🎯 波浪支撑/阻力位预测 (斐波那契回撤)</h3>
            <p>如果价格回落，以下几个位置可能提供支撑（或者遇到阻力）：</p>
            <ul>
                <li>0.382 位置: <b>{fib_382:.2f}</b></li>
                <li>0.500 位置 (中位): <b>{fib_500:.2f}</b></li>
                <li>0.618 位置 (黄金分割): <b>{fib_618:.2f}</b></li>
            </ul>
        </div>
        
        <div class="card">
            <h3>📊 最近 5 天数据</h3>
            {df.tail(5)[['日期', '开盘', '收盘', '最高', '最低']].to_html(index=False, classes='dataframe')}
        </div>
        """
        
        return HTML_TEMPLATE.format(code=code, content=content)
        
    except Exception as e:
        error_msg = f"<div class='card'><h3>分析失败</h3><p>错误信息：{e}</p></div>"
        return HTML_TEMPLATE.format(code=code, content=error_msg)

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)
