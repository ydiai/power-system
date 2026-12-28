from . import distribution, loadflow, protection, renewable, substation, swgr22

DOMAINS = {m.KEY: m for m in (distribution, protection, loadflow, renewable, substation, swgr22)}
