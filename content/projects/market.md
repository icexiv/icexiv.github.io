#import "notist/ssg": Page;
@!Page { title: "Market", template: "project" }

#import "../components/media.not" as media;

按区域、大区或服务器查询国服与国际服实时行情，以挂单与成交双层分布、NPC 商店参考价线和制作成本关联辅助定价与比价。

- 跨服挂单与近 30 天成交双层分布，标注最低价、P25 / P50 / P75 区间与日均销量
- 集成金币商店与 NPC 兑换来源标签，在价格条和服务器分布图中标出 NPC 参考价线
- 物品详情支持 8 职业制作配方成本实时估算与合成用途联动，一键跳转 DB 与鱼糕时钟
- 首页个人收藏分组与最近浏览（支持本地 JSON 导入导出）及魔晶石行情专题

#media.screenshot[
![Market 物品「8级暗物质」行情详情页截图，展示商店与兑换来源标签、挂单与成交双层分布及 NPC 商店参考价线；行情为截图时的数据](../assets/market-screenshot-hidpi.png)
]

### 配方成本与魔晶石专题

可制作与中间材料物品直接展示材料实时查价、勾选估算成本与下游合成用途；魔晶石专题页按颜色、品级与属性集中对比全部常规魔晶石行情。

#media.spread[
![Market 物品「卡扎纳尔锭」详情页，展示 8 职业制作配方材料实时查价、下游合成用途与 NQ/HQ 双行分布](../assets/market-crafting.webp)

![Market 魔晶石行情专题页，按颜色、品级与属性集中展示最低挂单、成交均价与日销量](../assets/market-materia.webp)
]
