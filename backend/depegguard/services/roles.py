"""Hai sổ quyền: ai đang giữ role nào (getRoleMember của AccessControlEnumerable, v2) và tra cứu một ví."""
from __future__ import annotations

from depegguard.domain import roles as R
from depegguard.infra.chain import Chain


def _contract(chain: Chain, name: str):
    return chain.require_registry() if name == R.REGISTRY else chain.certificate


def ledgers(chain: Chain) -> list[dict]:
    out = []
    for led in R.LEDGERS:
        c = _contract(chain, led["contract"])
        roles = []
        for r in R.roles_of(led["contract"]):
            members, admin = [], None
            if c is not None:
                n = chain.call(c.functions.getRoleMemberCount, r["id"])
                members = [chain.call(c.functions.getRoleMember, r["id"], i) for i in range(n)]
                admin = R.role_name(chain.call(c.functions.getRoleAdmin, r["id"]))
            roles.append({"name": r["name"], "short": r["short"], "id": "0x" + r["id"].hex(), "idNote": r["idNote"],
                          "can": r["can"], "admin": admin, "members": members})
        out.append({"contract": led["contract"], "title": led["title"], "address": c.address if c is not None else None,
                    "roles": roles})
    return out


def lookup(chain: Chain, address: str) -> dict[str, bool | None]:
    """{nhãn role: có/không}; None nếu contract đó chưa cấu hình."""
    res: dict[str, bool | None] = {}
    for led in R.LEDGERS:
        c = _contract(chain, led["contract"])
        for r in R.roles_of(led["contract"]):
            res[r["short"]] = None if c is None else bool(chain.call(c.functions.hasRole, r["id"], address))
    return res


def matrix() -> dict:
    return {"cols": R.MATRIX_COLS,
            "rows": [{"action": a, "where": w, "allowed": [c in allowed for c in R.MATRIX_COLS]} for a, w, allowed in R.MATRIX]}
