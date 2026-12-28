from . import distribution, loadflow, protection, renewable

DOMAINS = {m.KEY: m for m in (distribution, protection, loadflow, renewable)}
