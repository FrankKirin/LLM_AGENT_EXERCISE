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
| hs_codes/electronics.md | HS2022：8541.41 LED / 8541.42 未组装光伏电池 / 8541.43 光伏组件 / 8516.21、8516.29 电取暖及土壤加热 | 税则子目 | ☐ |
| hs_codes/toys.md | 9503.00.10 儿童乘骑带轮玩具 / 9503.00.60 智力玩具 | 税则子目 | ☐ |
| hs_codes/machinery.md | 8421 过滤净化 / 8450 洗涤设备 / 8452 缝纫机 / 8479.50 工业机器人（非 HS2022 新增） | 税则品目 | ☐ |
| hs_codes/machinery.md | 旧机电装运前检验属进口旧机电要求，不是出口法检 | 海关进口旧机电规章 | ☐ |
| hs_codes/apparel.md | 6111/6209 婴幼儿服装 / 6201.20 男式大衣 / 6103.42 棉制长裤 / 6104.42 棉制连衣裙 / 6504 编结帽、6505 纺织帽 | 税则子目 | ☐ |
| hs_codes/food.md | 0712 干制蔬菜 / 0701–0709 新鲜 / 0710 冷冻 / 0711 暂时保藏 / 1902.30 即食面条 / 2005.10 均化蔬菜 | 税则品目 | ☐ |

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
| longdocs/un38_3_full_process.md | 八项测试参数（T1-T8）：T5 57±4°C、T6 重锤+圆棒/挤压、T7 2 倍最大持续充电电流、T8 最大放电电流 | UN Manual Part III §38.3 | ☐ |

### D. 提单单证惯例（对照 UCP600 / 海运惯例）

| 文件 | 关键断言 | 核对来源 | 状态 |
|---|---|---|---|
| bl_fields/parties.md | 记名=To ABC Co. / 指示=To order of ABC Co. | UCP600 + 海运惯例 | ☐ |
| bl_fields/parties.md | 记名不可背书转让 | 海运惯例 | ☐ |
| glossary/bl_documents.md | M/R = Mate's Receipt（大副收据），非 Manifest | 海运惯例 | ☐ |
| bl_fields/container_seal.md | 开顶箱简写 20'OT；20'TF 非标准简称 | ISO 箱型/海运惯例 | ☐ |

### E. 港口代码（对照 UN/LOCODE）

| 文件 | 关键断言 | 核对来源 | 状态 |
|---|---|---|---|
| rates_and_ports/port_codes.md | 杰贝阿里 AEJEA（非 AEDXB）；上海/深圳港区码与机场码区分 | UN/LOCODE | ☐ |
| rates_and_ports/port_codes.md | DEHAM 汉堡 / NLRTM 鹿特丹 / CNSHA 上海（行业常用口径，最新版 UN/LOCODE 港区条目为 CNSHG） | UN/LOCODE | ☐ |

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
| `0712.*蔬菜（干制` | 0712 是干制不是新鲜（旧错误格式） | food.md |
| `有效期.*1 年.*UN38` | 把承运人要求写成标准有效期 | 4 个文件 |
| `空运（3` | 运输方式代码 3 是铁路，空运是 5 | customs_declaration.md |
| `8516\.20` | HS 无 8516.20，应为 8516.21/8516.29 | electronics.md |
| `8541\.40` | HS2022 已拆为 8541.41/42/43/49 | electronics.md |
| `6104\.22\s*棉制连衣裙` | 6104.22 是棉制套装，连衣裙为 6104.42 | apparel.md |
| `6103\.32\s*棉制长裤` | 6103.32 是棉制夹克/上衣，长裤为 6103.42 | apparel.md |
| `6201\.11` | HS2022 改为 6201.20 | apparel.md |
| `6101/6102.*婴幼儿` | 婴幼儿服装为 6111/6209 | apparel.md |
| `2005\.10\s*混合蔬菜` | 2005.10 是均化蔬菜，混合蔬菜为 2005.99 | food.md |
| `\*\*1904\*\*.*方便面` | 方便面归 1902.30，非 1904.10 | food.md |
| `55±2\s*°C` | UN38.3 T5 为 57±4°C | un38_3_full_process.md |
| `过充至\s*2\s*倍额定电压` | T7 为 2 倍最大持续充电电流 | un38_3_full_process.md |
| `M/R\s*\|\s*Manifest` | M/R 是 Mate's Receipt 大副收据 | bl_documents.md |
| `20'TF` | 开顶箱简写为 20'OT | container_seal.md |
| `杰贝阿里\s*\|\s*AEDXB` | 杰贝阿里 UN/LOCODE 为 AEJEA | port_codes.md |
| `旧机电：装运前检验` | 属进口要求，不是出口法检 | export_licenses.md |
| `CO.*享 RCEP` | 一般原产地证 CO 不产生优惠税率 | export_licenses.md / export_licenses_system.md |
| `锂电池出口 = 法检（电池类）` | 仅部分电池可能涉及法检 | export_licenses_system.md |
| `RCEP 原产地声明` | RCEP 不适用于欧盟进口 | hamburg_port.md |
| `W/M plus 45%` | 混合计费应为 W/M plus Ad Valorem | surcharge_table.md |

## 核查流程

1. 每年税则更新后（通常 1 月），对照当年《进出口税则》核对 A 节
2. Incoterms 版本更新时核对 B 节
3. UN Model Regulations 修订时核对 C 节
4. 每次语料批量入库前跑 `scripts/check_corpus_errors.py`
5. 核对后在状态列标记 ✅ + 年份 + 核对人
