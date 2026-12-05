"""DepegGuard backend (FastAPI). Lớp theo §B.4 bản kế hoạch:

api/       router FastAPI, schema Pydantic, dependency (phiên, CSRF, require_role)
services/  nghiệp vụ: auth, alerts, operations, evidence, certificates, roles
store/     dữ liệu vận hành: SQLAlchemy 2 + Alembic (SQLite)
infra/     tích hợp: chain (Web3.py), artifacts, ipfs, crypto, vault
domain/    hằng số và quy tắc thuần Python, đọc alerts.json
"""
