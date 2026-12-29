import hashlib
from typing import Optional
from fastapi import Header, HTTPException
from backend.config import get_admin_password


def make_admin_token() -> str:
    raw = f"guidely-admin:{get_admin_password()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def verify_login(role: str, password: str) -> dict:
    clean_role = role.strip().lower()
    if clean_role == "reader":
        return {"role": "reader", "token": ""}

    if clean_role == "admin":
        if password != get_admin_password():
            raise HTTPException(status_code=401, detail="Invalid admin password.")
        return {"role": "admin", "token": make_admin_token()}

    raise HTTPException(status_code=400, detail="Role must be 'reader' or 'admin'.")


def require_admin(
    x_user_role: Optional[str] = Header(default=None),
    x_admin_token: Optional[str] = Header(default=None),
):
    if x_user_role and x_user_role.strip().lower() == "reader":
        raise HTTPException(
            status_code=403,
            detail="Reader role cannot modify documents. Please log in as Admin.",
        )

    expected = make_admin_token()
    if x_user_role and x_user_role.strip().lower() == "admin":
        if x_admin_token not in {expected, get_admin_password()}:
            raise HTTPException(
                status_code=401,
                detail="Invalid or missing admin token.",
            )
    elif x_admin_token is not None:
        if x_admin_token not in {expected, get_admin_password()}:
            raise HTTPException(
                status_code=401,
                detail="Invalid admin token.",
            )
