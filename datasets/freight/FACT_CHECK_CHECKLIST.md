# 语料事实核查清单

本清单用于定期核对 `datasets/freight/` 下所有语料的关键事实断言。
每年税则/标准更新时跑一遍，逐条标记"已核对/年份/来源"。

## 核查范围

### A. HS 编码（对照《进出口税则》当年版）

| 文件 | 关键断言 | 核对来源 | 状态 |
|---|---|---|---|
| hs_codes/lithium_battery.md | 8507.60 = 锂离子蓄电池 | 税则品目注释 | ☐ |
| hs_codes/lithium_battery.md | 8507.60 项下 10 位商品编号按当年《进出口税则》与单一窗口核验，不固定列举 | 当年《进出口税则》/单一窗口 | ☐ |
| hs_codes/electronics.md | 8517.13 手机 / 8542.31 处理器 / 8542.32 存储器 | 税则子目 | ☐ |
| hs_codes/toys.md | 9503.00.10 儿童乘骑带轮玩具 / 9503.00.60 智力玩具 | 税则子目 | ☐ |
| hs_codes/machinery.md | 8421 过滤净化 / 8450 洗涤设备 / 8452 缝纫机 | 税则品目 | ☐ |
| hs_codes/apparel.md | 6201 男式大衣 / 6203 男式长裤 / 6103 针织男式套装、夹克、长裤 / 6104 针织女式套装、连衣裙 | 税则品目 | ☐ |
| hs_codes/food.md | 0712 干制蔬菜 / 0701–0709 新鲜 / 0710 冷冻 / 0711 暂时保藏 | 税则品目 | ☐ |

### B. 贸易术语（对照 ICC Incoterms 2020）

| 文件 | 关键断言 | 核对来源 | 状态 |
|---|---|---|---|
| incoterms/FOB.md | Free On Board，风险转移=装上船 | Incoterms 2020 | ☐ |
| incoterms/CIF.md | Cost Insurance and Freight，风险转移=装上船 | Incoterms 2020 | ☐ |
| incoterms/CIP.md | **Carriage** and Insurance Paid，风险转移=交第一承运人 | Incoterms 2020 | ☐ |
| incoterms/CFR.md | Cost and Freight，不含保险 | Incoterms 2020 | ☐ |
| incoterms/FCA.md | Free Carrier，风险转移=交第一承运人 | Incoterms 2020 | ☐ |
| incoterms/EXW.md | Ex Works，卖方责任最小 | Incoterms 2020 | ☐ |
| incoterms/DDP.md | Delivered Duty Paid，卖方责任最大 | Incoterms 2020 | ☐ |

### C. UN 编号与危险品（对照 UN Model Regulations）

| 文件 | 关键断言 | 核对来源 | 状态 |
|---|---|---|---|
| customs/un38_3_lithium.md | UN3480 单独运输 / UN3481 装在设备中 | UN Model Regs | ☐ |
| customs/un38_3_lithium.md | UN38.3 标准本身不设有效期 | UN Manual Part III §38.3 | ☐ |
| customs/un38_3_lithium.md | UN3292 金属钠/钠合金电池（4.3 类）；钠离子电池 UN3551（9 类） | UN Model Regs | ☐ |
| longdocs/un38_3_full_process.md | 八项测试参数（T1-T8） | UN Manual Part III §38.3 | ☐ |

### D. 提单单证惯例（对照 UCP600 / 海运惯例）

| 文件 | 关键断言 | 核对来源 | 状态 |
|---|---|---|---|
| bl_fields/parties.md | 记名=To ABC Co. / 指示=To order of ABC Co. | UCP600 + 海运惯例 | ☐ |
| bl_fields/parties.md | 记名不可背书转让 | 海运惯例 | ☐ |

### E. 港口代码（对照 UN/LOCODE）

| 文件 | 关键断言 | 核对来源 | 状态 |
|---|---|---|---|
| rates_and_ports/port_codes.md | CNSHA 上海 / DEHAM 汉堡 / NLRTM 鹿特丹 | UN/LOCODE | ☐ |

## 已知错误模式（grep 防线）

以下模式出现在语料中即报警，详见 `scripts/check_corpus_errors.py`：

| 模式 | 含义 | 涉及文件 |
|---|---|---|
| `铅酸以外.*8507` | 把 8507.60 误标为"铅酸以外" | lithium_battery.md |
| `Cartage` | CIP 英文全称写错 | CIP.md |
| `越过船舷` | Incoterms 2000 旧措辞 | FOB.md 等 |
| `8413.*冷藏` | 8413 是泵不是冷藏设备 | lithium_battery.md |
| `8421.*洗涤` | 8421 是过滤净化不是洗涤 | machinery.md |
| `6204.*男式` | 6204 是女式不是男式 | apparel.md |
| `0712.*新鲜` | 0712 是干制不是新鲜 | food.md |
| `有效期.*1 年.*UN38` | 把承运人要求写成标准有效期 | 4 个文件 |

## 核查流程

1. 每年税则更新后（通常 1 月），对照当年《进出口税则》核对 A 节
2. Incoterms 版本更新时核对 B 节
3. UN Model Regulations 修订时核对 C 节
4. 每次语料批量入库前跑 `scripts/check_corpus_errors.py`
5. 核对后在状态列标记 ✅ + 年份 + 核对人
