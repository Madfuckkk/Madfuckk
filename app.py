from flask import Flask
import akshare as ak
app = Flask(__name__)

@app.route('/')
def hello():
    try:
        # 获取平安银行000001的近期数据
        df = ak.stock_zh_a_hist_em(symbol="000001", period="daily", start_date="20240101", adjust="qfq")
        return f"<h3>数据获取成功！</h3><p>最新数据如下：</p>{df.tail(5).to_html()}"
    except Exception as e:
        return f"数据获取失败，接口可能在维护。错误：{e}"

import os

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)
    
