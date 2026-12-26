"""Frame conditions, group statistics and a bounded, optional live preview."""
import csv
import re
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from . import analysis as a


class Bits(str):
    """Keep physical ID numbers, including PyBSI's zero-based ROI IDs."""
    def __new__(cls, text, ids):
        obj=str.__new__(cls,text)
        obj.ids=tuple(ids)
        return obj


def groups(spec, repeat):
    """Named groups: A:1-5,8; B:9-12. Overlap between groups is intentional."""
    if repeat<1 or repeat>1000000:
        raise ValueError("Gates / Loop 超出范围")
    if not spec.strip():
        spec = "All:*"
    out = {}
    for part in re.split(r"[;\n]+", spec.strip().strip(";")):
        name, sep, numbers = part.partition(":")
        name = name.strip()
        if not sep or not name or name in out:
            raise ValueError("组名须唯一，例如 A:1-5; B:6-10")
        gates = set()
        for r in numbers.split(","):
            r = r.strip()
            if r == "*":
                r = f"1-{repeat}"
            if not re.fullmatch(r"\d+(-\d+)?", r):
                raise ValueError("Gate 编号格式错误，例如 A:1-5,8")
            ends = list(map(int, r.split("-")))
            if not 1 <= ends[0] <= ends[-1] <= repeat:
                raise ValueError(f"{name} 的 Gate 超出 1–{repeat}")
            gates.update(range(ends[0], ends[-1]+1))
        out[name] = sorted(gates)
    return out


def condition(text, frames):
    """Boolean grammar, no eval. Missing referenced frames always stay pending."""
    if not text.strip():
        return lambda data: True
    s = re.sub(r"\s+", "", text.upper().replace("，", ",")).replace("AND","&").replace("OR","|")
    tokens = re.findall(r"F\d+|TOTAL|>=|<=|!=|==|[=<>]|[()&|]|\[\d*(?:,\d+)*\]|\d+", s)
    if "".join(tokens) != s or len(tokens)>200:
        raise ValueError("条件示例 (F1=2 & F2=1) | F1=[1,3]")
    it = iter(tokens)
    tok = next(it, None)
    needed = set()
    def pop():
        nonlocal tok
        old, tok = tok, next(it, None)
        return old
    def term():
        if tok == "(":
            pop()
            fn = expression()
            if pop() != ")":
                raise ValueError("条件缺少右括号")
            return fn
        field, op, value = pop(), pop(), pop()
        if not field or not (field.startswith("F") or field == "TOTAL") or op not in ("=","==","!=","<",">","<=",">=") or not value:
            raise ValueError("请使用 F1=2、F2=[1,3] 或 TOTAL>=2")
        index = None if field=="TOTAL" else int(field[1:])
        if index is not None and not 1 <= index <= frames:
            raise ValueError(f"{field} 超出每 Loop 帧数")
        needed.update(range(1, frames+1) if index is None else [index])
        if value.startswith("["):
            if index is None or op not in ("=","==","!="):
                raise ValueError("位置条件示例 F1=[1,3]")
            ids = [] if value=="[]" else list(map(int, value[1:-1].split(",")))
            if len(set(ids)) != len(ids):
                raise ValueError("位置不可重复")
            def exact(d):
                bits = d[index]
                positions=getattr(bits,"ids",range(1,len(bits)+1))
                if not set(ids).issubset(positions):
                    raise ValueError("位置超过 PyBSI ROI 数量")
                return (set(ids)=={i for i,b in zip(positions,bits) if b=="1"}) != (op=="!=")
            return exact
        if not value.isdigit():
            raise ValueError("请输入非负整数")
        n = int(value)
        def count(d):
            k = d[index].count("1") if index else sum(d[i].count("1") for i in range(1,frames+1))
            return {"=":k==n,"==":k==n,"!=":k!=n,">":k>n,"<":k<n,">=":k>=n,"<=":k<=n}[op]
        return count
    def conjunction():
        items=[term()]
        while tok=="&":
            pop()
            items.append(term())
        return lambda d: all(f(d) for f in items)
    def expression():
        items=[conjunction()]
        while tok=="|":
            pop()
            items.append(conjunction())
        return lambda d: any(f(d) for f in items)
    fn=expression()
    if tok is not None:
        raise ValueError("条件之间请使用 & 或 |")
    return lambda d: fn(d) if needed.issubset(d) else None


def same_variable(left, right):
    try:
        from decimal import Decimal, InvalidOperation
        return Decimal(str(left)) == Decimal(str(right))
    except InvalidOperation:
        return str(left)==str(right)


def source_files(folder,variable,single):
    import json
    base=folder/"images" if (folder/"images").is_dir() else folder
    meta=folder/"experiment.json"
    experiment=json.loads(meta.read_text(encoding="utf-8-sig")) if meta.exists() else {}
    matches=[]
    if base.is_dir():
        for info in base.glob("*/group.json"):
            cfg=json.loads(info.read_text(encoding="utf-8-sig"))
            if same_variable(cfg.get("var_value"), variable) or (single and cfg.get("var_value") is None):
                matches.append((info.parent/"occupancy.csv",cfg))
    if len(matches)>1:
        raise ValueError(f"Variable {variable} 有多组相机数据，请单独选择")
    if matches:
        log,cfg=matches[0]
        return log,cfg,experiment
    direct=folder/"occupancy.csv"
    if direct.exists():
        info=folder/"group.json"
        cfg=json.loads(info.read_text(encoding="utf-8-sig")) if info.exists() else {}
        if cfg and cfg.get("var_value") is not None and not same_variable(cfg.get("var_value"),variable):
            raise ValueError("组配置和 Variable 不一致")
        return direct,cfg,experiment
    safe=str(variable).replace(".", "p").replace("-", "m")
    log=folder/safe/"arraylog.csv"
    if not log.exists() and single:
        log=folder/"arraylog.csv"
    return log,{},experiment


def occupancy(root, variable, frames, single=False):
    if not str(root).strip():
        raise ValueError("请选择本次实验的 PyBSI 目录")
    folder=Path(root)
    if not folder.is_dir():
        raise ValueError("未找到 PyBSI 目录")
    log,cfg,meta=source_files(folder,variable,single)
    if not log.exists():
        return {}
    if int(cfg.get("cycle",meta.get("cycle",frames)))!=frames:
        raise ValueError("Frames / Loop 与相机记录的 cycle 不一致")
    result={}
    size=None
    ids=set()
    variables={}
    with log.open(encoding="utf-8-sig", newline="") as f:
        rows=csv.DictReader(line for line in f if line.endswith("\n"))
        if not rows.fieldnames:
            return {}
        header=rows.fieldnames
        cols=sorted((int(k[2:]),k) for k in header if re.fullmatch(r"ID\d+",k))
        if len(header)!=len(set(header)) or "local_index" not in header:
            raise ValueError(f"{log} 表头异常")
        if log.name=="occupancy.csv":
            if not cols or len({x for x,_ in cols})!=len(cols):
                raise ValueError("需要唯一的 ID 位置列")
        elif "occupancy" not in header:
            raise ValueError("缺少 occupancy")
        pending=[]
        for row in rows:
            if None in row or None in row.values():
                raise ValueError(f"{log} 第 {rows.line_num} 行不完整")
            if row.get("global_index"):
                gid=int(row["global_index"])
                if gid<1 or gid in ids:
                    raise ValueError("重复或无效的 global_index")
                ids.add(gid)
            vi=int(row.get("var_index") or cfg.get("var_index",0))
            if vi<0 or vi!=cfg.get("var_index",vi):
                raise ValueError("相机变量编号不符")
            value=row.get("var_value","").strip()
            if value and (not same_variable(variables.setdefault(vi,value),value)
                          or (cfg.get("var_value") is not None and not same_variable(cfg["var_value"],value))):
                raise ValueError("相机变量值冲突")
            pending.append((row,vi))
        for row,vi in pending:
            xs=meta.get("variables") or []
            value=variables.get(vi,cfg.get("var_value",xs[vi] if vi<len(xs) else None))
            if value is None and not single and log.name=="occupancy.csv":
                raise ValueError("相机表缺少变量值")
            if value is not None and not same_variable(value,variable):
                continue
            i=int(row["local_index"])
            if cols:
                vals=[float(row[k]) for _,k in cols]
                if not all(x in (0,1) for x in vals):
                    raise ValueError("占据值须为 0/1")
                bits="".join(str(int(x)) for x in vals)
            else:
                bits=row["occupancy"].strip()
            if i<1 or not re.fullmatch("[01]+",bits) or size not in (None,len(bits)):
                raise ValueError(f"{log} 帧 {i} 占据数据异常")
            size=len(bits)
            l,j=divmod(i-1,frames)
            cycle=result.setdefault(l+1,{})
            if j+1 in cycle:
                raise ValueError(f"{log} 出现重复帧 {i}，请分开不同批次")
            cycle[j+1]=Bits(bits,[x for x,_ in cols] if cols else range(1,len(bits)+1))
    return result


def summarize(d, repeat, channels, spec, rule, camera, frames, bin_us, sem_by, single=True, audit=None, on_group=None, roi_ps=None, occupancy_counts=None):
    """Use identical complete loops for all groups and channels."""
    if set(d.channels)!=set(channels):
        raise ValueError("通道与本次设置不一致")
    expected=set(range(1,repeat+1))
    valid=set(d.loops)
    for c in d.channels.values():
        seen={}
        for l,g in zip(c.loops,c.gates):
            if g>repeat:
                raise ValueError("数据中的 Gate 超过 Gates / Loop")
            seen.setdefault(l,set()).add(g)
        valid.intersection_update(l for l,g in seen.items() if g==expected)
    test=condition(rule,frames)
    log=occupancy(camera,d.variable,frames,single) if rule.strip() else {}
    mask={l:test(log.get(l,{})) for l in valid}
    if audit is not None:
        for l in sorted(d.loops):
            status="不完整" if l not in valid else {True:"通过",False:"排除",None:"待匹配"}[mask[l]]
            audit.append((d.variable,l,status,"   ".join(f"F{i}={bits}  ID{[x for x,b in zip(bits.ids,bits) if b=='1']}" for i,bits in sorted(log.get(l,{}).items()))))
    keep=[l for l,ok in mask.items() if ok]
    if occupancy_counts is not None:
        for l in keep:
            for frame,bits in log.get(l,{}).items():
                counts=occupancy_counts.setdefault(frame,{})
                for site,bit in zip(bits.ids,bits):
                    cell=counts.setdefault(site,[0,0])
                    cell[0]+=int(bit)
                    cell[1]+=1
    pending=sum(ok is None for ok in mask.values())
    result={}
    for name, group in groups(spec,repeat).items():
        if not keep:
            break
        selected={}
        for ch,c in d.channels.items():
            take=np.isin(c.loops,keep)&np.isin(c.gates,group)
            selected[ch]=a.Channel(c.loops[take],c.gates[take],c.counts[take],
                c.times_ps[np.repeat(take,c.counts)],c.durations_ps[take] if d.measured else None)
        subset=a.Data(d.path,d.variable,tuple(sorted(keep)),selected,())
        if roi_ps is not None:
            from .comparison import crop
            subset=crop(subset,roi_ps)
        if on_group is not None:
            on_group(name,subset)
        stats=a.analyze(subset,bin_us=bin_us)
        if roi_ps is not None:
            for stat in stats.values():
                stat.edges_us=stat.edges_us+roi_ps[0]/1e6
        trend=a.trends({d.variable:subset},sem_by=sem_by)[d.variable]
        result[name]={ch:(stats[ch],trend[ch]) for ch in channels}
    return result, (len(keep),len(valid),pending,len(d.loops)-len(valid))


class Preview:
    """Single producer. Retain completed loops only; do not wait for rendering."""
    def __init__(self, cfg):
        self.repeat=cfg.repeat
        self.channels=tuple(cfg.signals)
        self.variables=tuple(map(str,cfg.variables))
        self.loops=[]
        self.active=[]
        self.enabled=False
        self.tags=0
        self.warning=""
        self.skipped=False

    def receive(self,row,variable,loop,gate,start,end,tags):
        if self.warning:
            return
        if not self.enabled:
            self.skipped=True
            return
        try:
            if gate==1:
                self.active=[]
            if gate!=len(self.active)+1:
                self.skipped=True
                return
            self.tags+=sum(map(len,tags.values()))
            if self.tags>3000000 or len(self.loops)*self.repeat+gate>100000:
                self.warning="预览达到缓存上限，后续请用已保存文件 分析"
                self.active=[]
                return
            self.active.append(SimpleNamespace(variable=str(variable),loop=loop,gate=gate,
                duration_ps=int(end)-int(start),tags=tags))
            if gate==self.repeat:
                self.loops.append(self.active)
                self.active=[]
        except Exception as exc:
            self.warning=f"预览停止 · {exc}"
