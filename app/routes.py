"""Flask DApp (KHUNG - chưa cài đặt).

Rubric mục 2: >=3 chức năng on-chain, <=1 lỗi tx khi demo. Dự kiến 3 route:
  GET  /          hiển thị trạng thái
  GET  /alerts    đọc dữ liệu từ chuỗi
  POST /publish   gửi giao dịch
"""
from flask import Flask, render_template

app = Flask(__name__)


@app.route("/")
def index():
    # TODO: đọc trạng thái từ contract
    return render_template("index.html", total=0, stats={})


@app.route("/alerts")
def alerts():
    # TODO: đọc danh sách từ contract
    return render_template("alerts.html", coin="USDC", rows=[])


@app.route("/publish", methods=["GET", "POST"])
def publish():
    # TODO: mã hóa -> IPFS -> gửi tx
    return render_template("publish.html")
