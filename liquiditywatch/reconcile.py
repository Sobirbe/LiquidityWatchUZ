from decimal import Decimal

def compare(calculated, official):
    a,b = Decimal(str(calculated)),Decimal(str(official))
    if not a.is_finite() or not b.is_finite():
        raise ValueError("Nonfinite benchmark")
    if b == 0:
        return {"difference":str(a-b),"relative_pct":None,"status":"match" if a==0 else "material"}
    pct = abs((a-b)/b)*100
    return {"difference":str(a-b),"relative_pct":str(pct),"status":"match" if pct<=Decimal("0.5") else "minor" if pct<=2 else "material"}
