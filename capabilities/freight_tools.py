"""货代领域工具：检索之外的确定性能力（数据/计算型回答）。

设计判断标准（写进模块 docstring，供后续扩展参考）：
- 答案是**数据/计算**（编码、校验、时效值）→ 工具
- 答案是**知识/解释**（规则、流程、清单）→ 检索（rag/ 四策略）
- 两者重叠时先检索后工具——工具是检索覆盖不到时的补充，不是平行实现

四个工具的数据来源：
- hs_code_lookup / incoterms_explain：内置结构化数据（与 datasets/freight/ 文档同源）
- bl_field_check：内置校验规则（公开单证惯例）
- freight_rate_query：mock 数据（运价为时效数据，真实运价需接运价 API——
  时效数据进文档库 = 定时炸弹，文档不会自动过期，检索不会标注"这个数是几个月前的"）
"""

from langchain_core.tools import tool

# ==================== 数据源（与 datasets/freight/ 文档同源） ====================

_HS_CODES: dict[str, dict] = {
    "锂电池": {
        "hs_segment": "8507.60",
        "监管条件": ["部分电池出境检验（以现行法检目录为准）", "UN38.3 测试报告", "危险品申报（UN3480/UN3481，满足 SP188 等例外条件时按规定简化）"],
        "申报要点": ["化学体系（磷酸铁锂/三元锂）", "额定电压", "容量（Ah/Wh）"],
        "boundary": "10位码需按海关税则注释确定，本工具不覆盖",
    },
    "服装": {
        "hs_segment": "61/62 章（6103针织男式套装/夹克/长裤、6104针织女式套装/连衣裙、6110针织衫、6203机织男裤、6204机织女式套装/裤子）",
        "监管条件": ["原产地证书常见需求（FORM E、普惠制）", "输美纤维成分标签"],
        "申报要点": ["织法（针织/机织）", "材质（棉/涤纶/混纺按含量主次）"],
        "boundary": "具体税号按材质与品类在章内细分，本工具不覆盖",
    },
    "玩具": {
        "hs_segment": "9503",
        "监管条件": ["法检（GB 6675 玩具安全标准）", "输欧 EN 71", "输美 ASTM F963/CPSIA"],
        "申报要点": ["材质（塑料/毛绒/木/金属）", "适用年龄标签", "警示语"],
        "boundary": "电动玩具按'以娱乐为主要功能'整体归9503，本工具不覆盖细分",
    },
    "机械设备": {
        "hs_segment": "84 章（8421过滤净化设备、8450洗涤设备、8471电脑、8479未列名机械含8479.50工业机器人）",
        "监管条件": ["部分机械出口法检（按现行目录）", "进口旧机电（高风险清单）装运前检验 PPC 属进口要求", "部分目的地 SONCAP/COC"],
        "申报要点": ["品牌类型", "用途", "工作原理"],
        "boundary": "成套设备按主机部件归类，本工具不覆盖",
    },
    "食品": {
        "hs_segment": "07-21 章常见（0712干制蔬菜、1902面食如方便面1902.30、1904膨化谷物食品、2009果汁、2101咖啡茶提取物、0406奶酪）",
        "监管条件": ["法检（出境检验检疫+卫生证书）", "输美 FDA 注册", "输欧出口商备案"],
        "申报要点": ["成分", "加工方式（鲜/冻/干/罐头）", "转基因标注"],
        "boundary": "复合食品按主要成分或品名判断，本工具不覆盖",
    },
    "电子产品": {
        "hs_segment": "85 章（8517.13手机、8542芯片、8471电脑）",
        "监管条件": ["输欧 CE/RoHS/WEEE", "输韩 KC", "输沙特 SASO/IECEE"],
        "申报要点": ["品牌类型", "用途", "原理"],
        "boundary": "智能手表等按核心功能归类，本工具不覆盖",
    },
}

# 品类别名 → 标准品类名
_HS_ALIASES = {
    "电池": "锂电池", "锂电": "锂电池", "lithium": "锂电池",
    "衣服": "服装", "服饰": "服装",
    "公仔": "玩具", "潮玩": "玩具",
    "机器": "机械设备", "设备": "机械设备",
    "零食": "食品", "饮料": "食品",
    "手机": "电子产品", "芯片": "电子产品",
}

_INCO_TERMS: dict[str, dict] = {
    "EXW": {"risk_point": "卖方所在地交货给买方", "seller_costs": ["仅备货"], "buyer_costs": ["出口清关、国际运输、保险、进口清关全部"], "transport": "任意"},
    "FCA": {"risk_point": "交给第一承运人", "seller_costs": ["出口清关、运至交货点"], "buyer_costs": ["接手后全部费用"], "transport": "任意（集装箱货首选）"},
    "FOB": {"risk_point": "装运港装上船", "seller_costs": ["出口清关、装船"], "buyer_costs": ["海运费、海运保险、目的港费用、进口清关"], "transport": "仅海运"},
    "FAS": {"risk_point": "装运港船边", "seller_costs": ["运至船边"], "buyer_costs": ["装船、海运费、保险"], "transport": "仅海运"},
    "CFR": {"risk_point": "装运港装上船", "seller_costs": ["出口清关、运费至目的港"], "buyer_costs": ["海运保险、目的港费用"], "transport": "仅海运"},
    "CIF": {"risk_point": "装运港装上船（与FOB相同——初学者最常混淆点）", "seller_costs": ["出口清关、运费、保险（协会货物条款C险）"], "buyer_costs": ["目的港费用、进口清关"], "transport": "仅海运"},
    "CIP": {"risk_point": "交给第一承运人", "seller_costs": ["出口清关、运费、保险（协会货物条款A险）"], "buyer_costs": ["目的港费用、进口清关"], "transport": "任意"},
    "CPT": {"risk_point": "交给第一承运人", "seller_costs": ["出口清关、运费"], "buyer_costs": ["保险、目的港费用"], "transport": "任意"},
    "DAP": {"risk_point": "目的地交付", "seller_costs": ["至目的地全部费用（不含进口关税）"], "buyer_costs": ["进口关税、本地配送"], "transport": "任意"},
    "DPU": {"risk_point": "目的地卸货后交付", "seller_costs": ["至目的地全部费用含卸货"], "buyer_costs": ["进口关税"], "transport": "任意"},
    "DDP": {"risk_point": "目的地交付", "seller_costs": ["一切费用含进口关税与增值税"], "buyer_costs": ["仅接收后费用"], "transport": "任意"},
}

_TERM_ALIASES = {
    "工厂交货": "EXW", "船上交货": "FOB", "成本加保险费加运费": "CIF",
    "成本加运费": "CFR", "运费保险费已付": "CIP", "运费已付": "CPT",
    "目的地交货": "DAP", "关税已付交货": "DDP", "货交承运人": "FCA",
}

# 港口代码（内置速查——与 datasets/freight/rates_and_ports/port_codes.md 同源）
_VALID_PORTS = {
    "上海": "CNSHA / SHA", "宁波": "CNNGB / NGB", "深圳": "CNSZX / SZX",
    "广州": "CNGGZ / CNNSA", "青岛": "CNTAO / TAO", "天津": "CNTXG / XSG",
    "厦门": "CNXMN / XMN",
    "汉堡": "DEHAM / HAM", "鹿特丹": "NLRTM / RTM", "安特卫普": "BEANR / ANR",
    "勒阿弗尔": "FRLEH / LEH", "费利克斯托": "GBFXT / FXT", "比雷埃夫斯": "GRPIR / PIR",
    "洛杉矶": "USLAX / LAX", "长滩": "USLGB / LGB", "纽约": "USNYC / NYC",
    "奥克兰": "USOAK / OAK", "西雅图": "USSEA / SEA",
    "杰贝阿里": "AEJEA / DXB", "新加坡": "SGSIN / SIN", "巴生": "MYPKG / PKG",
}

# 箱型限重（吨）——GP/HQ 约 26-28 吨，框架箱不限
_CONTAINER_LIMITS: dict[str, float | None] = {
    "20'GP": 28.0, "40'GP": 28.0, "40'HQ": 28.0,
    "20'OT": None, "40'FR": None, "40'RF": None,
}

# 运价 mock（时效数据——真实运价需接运价 API，本 mock 仅演示接口形态）
_MOCK_RATES: dict[tuple[str, str], dict] = {
    ("上海", "汉堡"): {"rate": "$2000/TEU（mock）", "surcharges": ["BAF", "THC", "PSS"]},
    ("上海", "洛杉矶"): {"rate": "$1800/TEU（mock）", "surcharges": ["BAF", "AMS"]},
    ("深圳", "鹿特丹"): {"rate": "$2200/TEU（mock）", "surcharges": ["BAF", "THC", "ENS"]},
}


# ==================== 工具 ====================

@tool
def hs_code_lookup(category: str) -> str:
    """查询出口品类的 HS 编码段与监管条件。

    适用场景：客户问"XX出口HS编码是多少"、"XX要什么监管证件"——
    编码是确定性数据，检索文档可能写不全（10位码在税则注释里）。

    不适用场景：概念解释（"HS编码是什么"）——走检索。

    输出含 boundary 字段：工具不覆盖的细分（如10位码）明确提示查税则，
    而非让LLM编造。
    """
    key = _HS_ALIASES.get(category.strip(), category.strip())
    data = _HS_CODES.get(key)
    if data is None:
        supported = "、".join(_HS_CODES)
        return f"未收录品类：{category}。可查询品类：{supported}"
    return (
        f"品类：{key}\n"
        f"HS编码段：{data['hs_segment']}\n"
        f"监管条件：{'、'.join(data['监管条件'])}\n"
        f"申报要点：{'、'.join(data['申报要点'])}\n"
        f"边界说明：{data['boundary']}"
    )


@tool
def bl_field_check(fields: dict) -> str:
    """提单字段一致性校验（结构化检查）。

    适用场景：客户上传提单问"这单有问题吗"——
    校验是计算（特定输入→判断输出），检索只能提供规则知识。

    不适用场景：规则解释（"收货人字段什么含义"）——走检索。

    校验规则（公开单证惯例）：
    1. 收货人与通知方名字一致（实务惯例）
    2. 箱型与货重匹配（GP/HQ 限重约 26-28 吨）
    3. 目的港代码合法（对照内置港口表）
    4. 箱号格式（4字母+7数字）
    """
    issues = []

    consignee = fields.get("consignee", "")
    notify = fields.get("notify_party", "")
    if consignee and notify and consignee.strip() not in notify and notify.strip() not in consignee:
        issues.append(f"收货人与通知方不一致（惯例应一致）：consignee={consignee!r} vs notify={notify!r}")

    container_type = fields.get("container_type", "")
    gross_weight = fields.get("gross_weight_ton")
    if container_type and gross_weight is not None:
            limit = _CONTAINER_LIMITS.get(container_type)
            if limit is not None and gross_weight > limit:
                issues.append(
                    f"超重：{container_type} 限重约 {limit:.0f} 吨，实报 {gross_weight} 吨"
                )

    pod = fields.get("port_of_discharge", "")
    # 双向校验：中文名或代码任一命中即合法（_VALID_PORTS 键是中文名、值是代码）
    valid_codes = set(_VALID_PORTS.values())
    if pod and pod not in _VALID_PORTS and pod not in valid_codes:
        issues.append(f"目的港代码非法或未收录：{pod}")

    container_no = fields.get("container_no", "")
    if container_no and not (
            len(container_no) == 11
            and container_no[:4].isalpha()
            and container_no[4:].isdigit()
    ):
        issues.append(f"箱号格式非法（应为4字母+7数字）：{container_no}")

    if issues:
        return "consistent: false\nissues:\n" + "\n".join(f"- {i}" for i in issues)
    return "consistent: true\nissues: 无"


@tool
def incoterms_explain(term: str) -> str:
    """Incoterms 2020 术语结构化解释（风险转移点+费用划分）。

    适用场景：客户问"FOB和CIF差在哪"、"DDP为什么要谨慎"——
    LLM 参数化知识可能过时（DPU 是 2020 版新增，CIF 风险转移点易说错）。

    不适用场景：完整规则阅读（"帮我看FOB全文"）——走检索（citation 可回链）。

    与检索互补：文档给全文+引用，工具给结构化标准答案。
    """
    key = _TERM_ALIASES.get(term.strip(), term.strip().upper())
    data = _INCO_TERMS.get(key)
    if data is None:
        return f"未收录术语：{term}。支持：{'、'.join(_INCO_TERMS)}"
    return (
        f"术语：{key}\n"
        f"风险转移点：{data['risk_point']}\n"
        f"卖方承担：{'、'.join(data['seller_costs'])}\n"
        f"买方承担：{'、'.join(data['buyer_costs'])}\n"
        f"适用运输：{data['transport']}"
    )


@tool
def freight_rate_query(origin: str, destination: str) -> str:
    """查询海运运价（时效数据）。

    适用场景：客户问"上海到汉堡现在运价多少"——
    运价是时效数据，文档库必然过期（文档不会自动标注"这个数是几个月前的"）。

    不适用场景：运价构成解释（"运价单上THC是什么"）——走检索。

    注意：本工具为 mock 数据——真实运价需接运价 API（如 Freos/Slingshot
    或船司直连）。运价为时效数据进文档库 = 定时炸弹。
    """
    key = (origin.strip(), destination.strip())
    data = _MOCK_RATES.get(key)
    if data is None:
        return (
            f"未收录航线：{origin} → {destination}（mock 仅含三条航线）。"
            f"真实运价需接运价 API。"
        )
    return (
        f"航线：{origin} → {destination}\n"
        f"运价：{data['rate']}\n"
        f"附加费：{'、'.join(data['surcharges'])}\n"
        f"注意：运价为时效数据，本接口为 mock，真实运价需接运价 API"
    )


def build_freight_tools() -> list:
    """领域工具列表（供 domain/agentic_rag.py 追加到检索工具后）。"""
    return [hs_code_lookup, bl_field_check, incoterms_explain, freight_rate_query]
