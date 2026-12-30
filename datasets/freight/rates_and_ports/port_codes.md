# 常用港口代码（起运港与目的港）

海运单证中的港口代码——提单、报关单、运价查询都用代码标识港口。

## 中国主要起运港

| 港口 | 代码 | 说明 |
|---|---|---|
| 上海 | CNSHA / SHA | 全球最大集装箱港 |
| 宁波 | CNNGB / NGB | 上海以南，外贸吞吐第二 |
| 深圳（盐田/蛇口） | CNSZX / SZX | 华南主枢纽（UN/LOCODE：盐田 CNYTN、蛇口 CNSHK；YICT 为盐田码头代码，SZX 为机场码） |
| 广州（南沙） | CNGGZ / CNNSA | 珠江西岸（CNSGZ 是浙江嵊州，非广州） |
| 青岛 | CNTAO / TAO | 华北主枢纽（UN/LOCODE CNTAO；TAO 为机场/旧三字码） |
| 天津（新港） | CNTXG / XSG | 京津冀（UN/LOCODE CNTXG；XSG 为新港旧三字码） |
| 厦门 | CNXMN / XMN | 台湾海峡西岸 |

## 欧洲主要目的港

| 港口 | 代码 | 说明 |
|---|---|---|
| 汉堡 | DEHAM / HAM | 德国最大港，欧线主登陆港 |
| 鹿特丹 | NLRTM / RTM | 欧洲最大港 |
| 安特卫普 | BEANR / ANR | 比利时（安特卫普-布鲁日合并） |
| 勒阿弗尔 | FRLEH / LEH | 法国主港 |
| 费利克斯托 | GBFXT / FXT | 英国主港 |
| 比雷埃夫斯 | GRPIR / PIR | 中远海运欧线主港 |

## 北美主要目的港

| 港口 | 代码 | 说明 |
|---|---|---|
| 洛杉矶 | USLAX / LAX | 美西主港（与长滩 LB 相邻） |
| 长滩 | USLGB / LGB | 美西（与洛杉矶共港区） |
| 纽约/新泽西 | USNYC / NYC | 美东 |
| 奥克兰 | USOAK / OAK | 美西（与洛杉矶共运价圈） |
| 西雅图 | USSEA / SEA | 美西北 |

## 中东/东南亚

| 港口 | 代码 | 说明 |
|---|---|---|
| 杰贝阿里 | AEJEA / DXB | 中转枢纽（迪拜；UN/LOCODE AEJEA，DXB 为迪拜机场/城市码） |
| 新加坡 | SGSIN / SIN | 全球最大中转港 |
| 巴生港 | MYPKG / PKG | 马来西亚，中转枢纽 |
| 胡志明 | VNSGN / SGN | 越南主港 |
| 曼谷 | THBKK / BKK | 泰国主港 |

## 代码使用注意

- 提单港口代码与订舱、报关单一致——错代码 = 错港
- 同一港口可能有 UN/LOCODE、IATA 三字码、SMDG 码头码等不同代码（如上海 CNSHA/SHA，盐田 CNYTN/YICT）——实务按船公司/单证要求选择并区分体系
- UN/LOCODE 最新版中上海港条目为 CNSHG、深圳港为 CNSZP（CNSHA/CNSZX 对应机场条目）；行业与船公司单证仍常用 CNSHA/CNSZX 等城市/港区口径，填报前与订舱/船公司确认
- 内陆点（Inland Point）：目的港代码后加内陆点编号（如 HAM/XXX 内陆城市）

## 资料来源

港口代码依据 UN/LOCODE（联合国地点代码），本知识库基于公开编码整理。
