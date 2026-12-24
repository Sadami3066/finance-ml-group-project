# 数据合同

这是正式研究的字段要求。[现有数据与缺口](DATA_SOURCES.md)列出已取得的字段及其局限，[配置草案](../configs/research_spec.yaml)尚未冻结。

## 1. 先调查来源，再编写适配器

每类数据填写以下矩阵：来源/产品、权限、实际文件或接口、字段原名、定义与单位、历史起止、更新与修订、发布时间证据、下载时间、许可/再分发限制、负责人、复核人。

候选来源可以是教师完整课程包、学校数据库或其他有合法使用依据的来源。公开05-2精简包不等于完整多年研究面板；实际取数必须核查价格、历史估值、公告日期、行业和退出覆盖。

不能把“有接口”“成功读出几行”“存在当前快照”写成“已取得完整历史数据”。优先调查并保留以下案例：

- 正常持续上市、亏损转盈利、年报更正、行业变更、IPO、ST状态变化。
- 信号日停牌、买入涨停限制、卖出跌停限制、跨月停牌。
- 分红送转、换股或合并、退市和现金对价。
- 同键冲突、来源缺行、金额/比率单位不一致。

先做覆盖这些边界的纵向小样本，再取全量；正式取数后仍须全表检查。人工核验的具体证券应来自实际来源，不在计划书中预填核验成功。

## 2. 原始文件、版本与来源保留

原始文件只读。每个文件记录：

    source_id, relative_path, byte_size, sha256, provider,
    download_at, provider_version, coverage_start, coverage_end,
    row_count, schema_hash, license_note, access_method

标准表增加 source_id 和必要的source_row_id，能追溯原件。认证信息、浏览器cookie、个人账号和密钥不得进入仓库、日志或图表。

后下载的修订文件另存新版本。数据合并前比较新旧覆盖、键、单位和数值变化；不能覆盖旧原件后只留下一个文件名。公开课件许可和第三方数据许可分别判断。

## 3. 时间、ID、数值的统一约定

- 证券永久ID用于实体识别，交易代码作为带生效期的属性。证券更名不生成新的历史实体；换股到另一证券则按事件映射。
- 字符串保留前导零，交易所是独立字段；不能仅按六位代码跨市场连接。
- 业务日期用Date，精确时点使用Asia/Shanghai时间，文件内统一序列化规则并记录时区。
- 比率、收益、成本全部用小数；例如2%为0.02。价格为元/股，市值与成交额为元，成交量为股；适配器记录原始单位。
- float64用于研究计算，金额核验默认绝对误差不超过max(0.01元, 1e-10*该次资产规模)；ID、日期、记录数必须精确一致。容差不能用来放过业务错误。
- 缺失为null并带原因。NaN、正负无穷先隔离，不能当成零；合法的零值须与缺失区分。
- 证券状态和行业有效区间采用左闭右开区间。查询历史某天时只选覆盖该天的唯一记录。

## 4. 标准输入表

以下字段名是目标合同，适配器负责映射。必需/条件必需的判定影响证据等级。

### 4.1 securities：证券身份与存续

键：security_id。代码变更另用security_codes区间表。

| 字段 | 类型 | 含义与检查 |
| --- | --- | --- |
| security_id | string | 稳定实体ID，不得由当前简称生成 |
| exchange | string | 市场标识，须映射本研究范围 |
| instrument_type | string | 普通A股等类别 |
| listing_date | date | 上市日期 |
| delist_effective_date | date/null | 退市生效日；仅用于历史存续区间，不提前剔除未来退市股 |
| name_asof / code_asof | 区间表 | 按时点匹配，不能把当前属性当全部历史 |
| source_id | string | 来源 |

证券主清单必须覆盖历史退市、合并和退出证券，不能从今天仍上市的股票清单开始回溯并声称消除了幸存者偏差。代码、名称和公司行动的映射冲突须人工回源核实。不能直接按键取第一条。回测取数还须覆盖实际旧持仓及其后继资产，不因证券离开当期股票池就停止取得它的价格/事件。转换得到范围外资产时仍须估值或按有依据的规则退出，研究股票池排除不等于账本资产消失。

### 4.2 calendar：交易日历

键：exchange+trade_date。至少含is_open和开收盘时点。未来标签端点按所属市场实际交易日历生成，不用自然日、普通工作日或数据表下一条非空记录代替。

下一开盘端点如跨交易所存在差异，明确各证券日历和组合调仓事件的映射。默认市场范围内通常共享主要交易日，但仍须核查实际输入，不靠假设补日历。

### 4.3 daily_prices：原始日行情与复权

键：security_id+trade_date。

| 字段 | 单位/规则 |
| --- | --- |
| open_raw, close_raw | 元/股，成交价格有效时必须有限且为正 |
| adj_factor | 正数，同来源同口径；核对价格比，不依赖归一化基点 |
| prev_close_reference | 如来源提供，记录是否已因公司行动调整 |
| volume_shares, amount_cny | 股、元；零成交与缺失分别保留 |
| trading_status | 正常、停牌、无成交、终止等明确分类 |
| price_observed | 是否为该日实际价格，区别于来源沿用旧价 |
| source_id | 原件定位 |

open_raw×adj_factor等用于理想总收益标签和动量核验；实际原始价格账本另处理公司行动。不同来源的开盘价和复权因子不能未经核验拼接。

来源如返回停牌日沿用价格，不能据此认定可成交。把日期补齐只生成诊断网格，不补造价格或交易量。

### 4.4 daily_valuation：历史估值

键：security_id+trade_date。

必需字段：pe_ttm、total_market_cap_cny、来源、估值价格对应日期；如为公司基本面回溯计算的数据库历史值，保留历史版本说明。

缺失PE、零PE、负PE分别标记；不进入正EP共同池，但不自动解释为缺少公司盈利信息。市值须为正，total与free-float等口径不能混用。

PE同名不保证口径一致，必须确认TTM利润是否含非经常项目、归母口径、会计调整和历史修订。无法确认时写入局限和冻结决策。

### 4.5 annual_roe_versions：年报ROE与披露版本

业务键：security_id+report_period_end+version_id。

| 字段 | 要求 |
| --- | --- |
| report_period_end | 年报报告期末 |
| report_type | 必须明确annual，不按日期猜测报表类别 |
| first_ann_date | 该报告原始公布日，用于资料年龄 |
| version_ann_date | 该版本首次公开日，用于可用性选择 |
| published_at | 有精确时点则保留，默认主规则仍按日期保守匹配 |
| version_id, revision_flag | 可识别更正/修订 |
| roe_raw, roe_unit | 原始值与百分数/小数单位 |
| roe_decimal | 单位换算后的比率 |
| equity_basis_note | 加权/平均/期末权益等供应商定义 |
| vintage_quality | original_publication / vintage_available / latest_revised_unknown |
| source_id | 可回查来源 |

同报告期同公开日多版本仍冲突时停止，不能依下载顺序任取。若供应商只有ann_date和当前修订值，不能自行补造版本ID或虚构原始披露记录。

信号日选择步骤：

1. 先限制version_ann_date严格早于signal_date。
2. 在可用记录中选最新report_period_end。
3. 在该报告期中选最新已经可用的版本。
4. 计算距first_ann_date的自然日数，超过默认550天标为过旧。
5. 验证百分数换算，保留负值；不能把负ROE都当异常删除。

最新版本发布日期较新，不能使较旧报告期替代已经公布的新年报；也不能让版本修订重置原报告的年龄。

### 4.6 industry_history：历史行业

键：security_id+taxonomy+effective_from+version_id。含industry_code、effective_to、known_from及来源。

同一天一个证券在同一分类体系内应唯一。若只有当前行业，标记不能完成主历史行业口径；不能静默向前填满所有年份。不同版本的分类合并必须有可复查的映射。

known_from无法取得时，区分“供应商事后整理的历史生效分类”与严格可得时点，报告相应边界。

### 4.7 security_status_history：资格状态

包括ST/*ST、上市、退市生效、交易板块等区间。区间重叠、起止矛盾和空身份先停止；状态不能仅根据今天名称判断。

状态变动在信号资格和持有期事件分别应用：当月不再合格可以取消新目标，但已有持仓仍需进入退出与估值流程。

### 4.8 execution_flags：开盘方向交易限制

键：security_id+trade_date。

至少有停牌、是否存在有效开盘成交价格、来源提供的当日涨跌停限制价或等价历史规则标记。标准化为can_buy_at_open、can_sell_at_open和reason_code。

默认保守口径：

- 停牌、无有效开盘价：禁止相应开盘交易。
- 开盘达到上限：禁止买入；是否可卖出仍按另一方向规则判断。
- 开盘达到下限：禁止卖出；是否可买入仍按另一方向规则判断。
- 当时无价格限制的情形按来源历史规则，不硬编码所有股票始终10%或20%。

这不是逐笔排队成交模拟。价格未碰限制但实际深度不足仍可能影响成交，本研究未建立容量模型。

### 4.9 corporate_actions：权益与退出事件

事件键：security_id+event_id+version_id。包含事件类型、公告时间、生效日、权益登记日、支付/交付日、允许卖出日、数量比例、现金金额、后继证券ID、来源。交付日不自动等于允许卖出日。

至少能够核验持仓涉及的分红、送转/拆并、配股、证券转换、合并、退市兑付和清算：

- 现金分红应根据权益归属生成应收，到账前不能当作可用现金。
- 股份数量变化和原始价格变化相互对应，避免凭空增加或减少净值。
- 证券转换同时记录旧证券注销、新证券交付和现金对价；未交付资产用有来源的应收/待交付记录，不能提前交易。
- 配股等需要决策与资金的事件按冻结规则处理，默认不能在没有价格与权利价值依据时直接忽略。
- 税收、红利再投资等口径必须声明；主比例交易成本情景不等于已经模拟所有税收。

不能把复权因子当作全部公司行动信息，也不能把最后一条价格当作退市现金对价。

## 5. 特征与标签派生表

### 5.1 signal_calendar

键：exchange+signal_month。字段含signal_date、signal_at、decision_at、entry_at、exit_at。进入/退出均取实际日历开盘；label_end_at=exit_at。

在主方案中，decision_at为信号日18:00。信号日收盘行情可用于本月特征，日期型公告要求严格早于signal_date，避免把同日盘后披露当作收盘前已知信息。

### 5.2 universe_audit

对历史候选证券逐月记录，字段至少包括：

    security_id, signal_month, listed_at_signal, listing_age_days,
    st_at_signal, market_cap_valid, ep_reason, roe_reason, mom_reason,
    industry_reason, eligible_before_features, common_feature_eligible,
    first_exclusion_reason, all_reason_flags

首个排除原因按固定顺序统计，其他原因用独立布尔列保存。只有首因漏斗可加总，多个问题标记不能相加冒充总人数。

未来标签是否存在不进入common_feature_eligible。

### 5.3 features_raw与features_processed

键：security_id+signal_month。

原值表含ep、roe_annual、mom_12_2、market_cap、industry、各来源和信息日期。处理表增加winsor_lower/upper、winsor_value、z_value和transform_id。

同月所有模型共用同一份三特征共同池的变换结果。RIDGE1不能另用更大池估计z尺度后和RIDGE3比较。

### 5.4 labels

键：security_id+signal_month。标签不覆盖原特征：

    entry_at, exit_at, open_entry_raw, open_exit_raw,
    adj_entry, adj_exit, return_total_decimal, label_end_at,
    label_valid, label_missing_reason, source_id

理想标签公式：

    return_total = open_exit_raw * adj_exit / (open_entry_raw * adj_entry) - 1

价格端点必须精确命中日历，不因缺失改用下一个能交易日。标签缺失分为入口停牌、出口停牌、来源缺行、公司行动未解析、证券退出等。

标签表的有效样本只是预测评价配对集，不能重新定义当时选股资格；实际组合对不能买入和不能卖出的股票分别处理。

### 5.5 覆盖率

逐月至少保存：

- 初始候选数、当时资格通过数。
- 正EP数、ROE有效数、动量有效数、行业有效数。
- 三特征共同池数。
- 共同池中标签可配对数。
- 各原因排除数和未配对标签原因。

EP覆盖率的分母、共同池率的分母、标签配对率的分母分别注明。不能把未匹配、已匹配但值未知和明确为负/零合成一个“缺失”。

## 6. 连接、冲突与清洗规则

1. 每份输入先检查业务键、完整重复、空键、单位、日期范围、缺失和类别。
2. 完整副本只可在确认来源与全部业务字段相同后删除，并记录删除明细。
3. 同键不同值停止核查；不能先按ID去重。
4. 区间/as-of连接前验证右侧唯一性，连接后验证左侧行数、键和值未被意外改变。
5. 对保留样本按键比较原列，不能仅比较全表总和，因为样本变化会改变总和。
6. 字符串清空白、单位换算、缺失码转换逐项留痕；严格数值解析不能静默制造新null。
7. 来源不一致先保留差异表，明确权威来源与版本后处理。不得以更好收益决定使用哪份数据。

## 7. 固定数据核验案例

后续测试至少包含：

| 案例 | 预期 |
| --- | --- |
| PE=10 | EP=0.1；不是10，也不是0.01 |
| ROE原值18，单位百分数 | roe_decimal=0.18 |
| ROE=-5%，其余有效 | 保留-0.05，不因负值直接删除 |
| 3月25日公告，3月1日信号 | 不可使用 |
| 3月25日仅有公告日期，3月25日信号 | 主日期规则排除同日新版本 |
| 同一报告晚些时候修订 | 之前的信号保留旧版；版本未知则标边界 |
| 2019-12信号标签在2020-02-03结束，2020-01-23拟合 | 不能训练这条标签 |
| 2020-01信号的MOM | 使用2019-02至2019-12收益；端点2019-01末、2019-12末 |
| 行情少一行 | 先区分来源缺行/真实停牌，不用下一非空行代替端点 |
| 未来退市股票 | 生效前历史资格仍按当时规则判断 |
| 相同代码跨来源名称冲突 | 停止核实实体，不能凭代码直接连接 |
| 多个缺失原因重叠 | 漏斗首因与全部标记分别统计 |

测试案例应写成独立期望值，不能从待测函数再次计算“期望答案”。真实证券纵向抽查须提供来源证据。

## 8. 数据冻结与验收文件

冻结时至少存在：

    sources_manifest.json
    source_mapping.yaml
    data_dictionary.md
    data_quality_summary.json
    issue_register.csv
    sample_funnel.parquet
    source_vintage_limitations.md
    calendar_endpoint_checks.csv
    manual_case_review.md

这些文件尚未生成，名称是后续交付合同。生成后将相对路径和哈希写入运行manifest。

若缺少字段导致合同不能成立，填写问题、影响、可替代口径和证据等级，在正式测试前修订。不可用“AI认为合理”代替来源依据。
