# 实验与回测协议

**正式检验草案，尚未冻结。** 本文规定最终检验拟采用的口径。当前开发验证逐年选参、假设理想成交，采用[实验计划](PLAN.md)第 05、09 节。第 4.2 节的正式选参规则、受限成交与统计推断须在 S01 单独确认。

## 1. 实验注册、冻结与状态

每项研究实验记录：

    experiment_id, hypothesis_id, score_id, feature_set, model_spec_hash,
    universe_spec_hash, train_rule, selection_rule, policy_id,
    cost_bps, evidence_level, planned_at, test_unlocked_at,
    run_id, status, parent_experiment_id, change_reason

状态至少区分：planned、data_blocked、validation_running、frozen、test_running、completed、failed、exploratory。完成、失败和受阻均需有证据路径。

冻结对象包括配置、特征/标签定义、来源映射、样本掩码、模型网格、更新频率、主指标、四项主要检验、成本和缓冲规则。记录freeze时间、文件哈希、代码版本和已知测试信息。

正式测试解锁前只查看训练/验证性能、数据质量和合成案例；允许查看测试期字段完整性、时间键和来源问题，但不能通过反复跑测试表现修改方案。已经看过的课堂EP结果如实记录。

测试期技术修复须给出根因、错误示例、独立期望、修复差异和重跑记录。特征/股票池/参数/成交规则的科学选择变化另建exploratory实验，不覆盖原冻结结果。

## 2. 得分矩阵及训练目标

六个score_id：

| ID | 输入 | 输出 | 正式组合 |
| --- | --- | --- | --- |
| EP | zEP | zEP | 普通、缓冲 |
| EQ3 | zEP,zROE,zMOM | 三列算术平均 | 普通、缓冲 |
| RIDGE1 | zEP | 收益预测 | 预测消融为主 |
| RIDGE2 | zEP,zROE | 收益预测 | 预测消融为主 |
| RIDGE3 | zEP,zROE,zMOM | 收益预测 | 普通、缓冲 |
| RF3 | 同上 | 收益预测 | 普通、缓冲 |

均值预测HISTMEAN只用于数值预测基准：给同一个预测月份内所有股票相同的历史均值，不生成选股组合，不计算有意义的Rank IC。

所有监督模型目标为小数形式的理想下一持有期原始总收益。不要把下一月收益放进特征，不输入证券代码。EP和EQ3只是分数，不未经校准就拿去计算收益预测MSE。

## 3. 模型拟合的精确时序

定义fit事件为每年首个信号日的decision_at。对该年全部月份预测均使用此时拟合的模型；同月截面变换仍逐月计算。

    for year in validation_years or test_years:
        fit_asof = first_signal_decision_at(year)
        train = rows(signal_year >= 2015,
                     signal_at < fit_asof,
                     label_end_at < fit_asof,
                     common_features_valid,
                     label_valid)
        validate_no_future_information(train, fit_asof)
        fit model using normalized month-balanced weights
        for signal_month in this year:
            build current common cross-section using current known X only
            predict without changing model settings
            persist predictions before joining realized labels for evaluation

例如2020年1月拟合时，2019年12月的标签仍可能未成熟，必须按实际label_end_at剔除。2021年拟合可以吸收此前已经成熟的2020年样本；这是预先约定的扩展训练，不是测试后重新选参。

验证每个候选均按2020、2021、2022三个fit事件生成36个月样本外预测。RIDGE3共6组，RF3共6组，总计12组主候选。模型网格和随机性见配置，不在测试后添加候选。

若验证中存在来源故障，先修复并以同一数据版本重跑全部受影响候选，不能让不同候选使用不同质量的数据。

## 4. 损失、权重与参数选择

### 4.1 训练权重

令训练中成熟且有效标签的月份集合有T个，每月有效样本N_t：

    w_it = 1 / (T * N_t)
    sum(w_it) = 1
    Ridge loss = sum(w_it * (y_it - intercept - X_it beta)^2)
                 + lambda * sum(beta_j^2)

截距不惩罚。使用库实现时写独立小矩阵验证其sample_weight和alpha缩放。若使用权重平均为1的另一种约定，必须相应调整alpha并证明预测等价；不以经验调参掩盖缩放错误。

随机森林将相同权重传给拟合，bootstrap和叶节点样本数规则单独按库定义记录；min_samples_leaf为样本条数，不是独立月份数。

### 4.2 验证选择

每个候选用同口径验证月度Rank IC均值选参；同月先共同样本配对。不得先拼成全验证面板只算一个相关。

候选技术失败不填零。数学上的常数预测，其IC为NA并单列；若候选缺少完整验证评价月份，则不参与直接完整月均排名，调查并报告，不按“剩下最好月份”选中。

指标差不超过0.0001，RIDGE3选更大lambda；RF3先选更小depth，再更大min_samples_leaf。其他设置固定，不能用测试期MSE打破平局。

选定RIDGE3的lambda用于RIDGE1、RIDGE2。记录这种固定配置消融与“每个特征集各自最优调参”的区别。

测试阶段使用冻结超参数，仅按年度规则重新拟合系数/树。保存各年训练起止、样本量、标签最大结束时间、权重和、模型哈希、库版本与种子。

## 5. 缺失、并列与无信号月

- IC仅使用当月三特征共同池中标签有效的股票；保存候选数和配对数，报告未来标签缺失。
- 排名采用平均名次计算Spearman；不能在有并列时套无并列的名次差简式。
- 标签异常须先核对价格和公司行动，主结果不按测试收益大小进行事后缩尾。
- 正常并列得分的持仓选择用永久ID稳定排序；记录并列比例。
- 若整个截面得分为常数，IC为NA。组合不依据ID人为选股：保留仍合格真实旧持仓的数量，不做等权再平衡、不新增，已不合格且能卖出的退出，余款保留现金；这是无信号政策，不是技术失败的替代。
- 技术失败、文件缺失、模型未加载时不执行无信号政策，应停止。
- 主推断要求冻结测试月历完整连续且配对月数至少30；缺月不压紧日历后继续套常规HAC。若缺失未解决，只报告有效月份描述值，主要推断标未完成。

## 6. 预测和排序指标

### 6.1 数值预测

对每月共同有效配对股票计算MSE_t，再对月份等权平均。HISTMEAN在每个fit事件中，由训练有效月份各自等权股票收益均值再等权平均得到；不能用整段测试实际均值。

    MSE_model = mean_t[mean_i[(y_it - yhat_it)^2]]
    R2_oos = 1 - sum_t[mean_i[(y_it - yhat_it)^2]]
                 / sum_t[mean_i[(y_it - historical_mean_at_fit)^2]]

分母为零则R²未定义。对RIDGE1/2/3、RF3与HISTMEAN在相同配对行上比较。EP和EQ3的MSE表项标“不适用：排序分数”，不设为零。

### 6.2 排序

    Pearson_IC_t = corr(score_it, y_it)
    Rank_IC_t = corr(average_rank(score_it), average_rank(y_it))
    ICIR = mean(IC_t) / sample_std(IC_t, ddof=1)
    ICIR_annual_convention = ICIR * sqrt(12)

标准差为零时不报告有限ICIR。年化ICIR只是约定缩放，不是组合IR，存在月度相关时也不证明独立性。

同时报告有效月数、均值、标准差、分位、正值比例、极端月份和累计IC；累计IC是加总，不是投资净值。

P1、P2使用配对月差，不能用两套不同月份的汇总均值直接相减做检验。ROC/AUC或“上涨准确率”不作为本研究主指标；若新增属于探索。

## 7. 目标持仓：普通与缓冲

信号共同池U_m有N只股票，稳定排名r_i从1到N，K=ceil(0.20*N)，保留线H=ceil(0.30*N)。

### 7.1 普通目标

取本月r_i<=K的股票。目标名单不使用次日收益、成交结果或后续缺失。每只的费前目标金额为本次开盘调仓前净资产V_minus/K。

### 7.2 缓冲目标

    current = actual_positive_positions_before_this_rebalance
    retained = current intersect U_m where rank <= H
    if count(retained) > K:
        retained = best K by current rank
    target = retained
    for stock in current month ranking:
        if stock not in target and count(target) < K:
            add stock to target

实际持仓是上次真实成交及后续事件后的持仓，不是上次目标名单。上一期买不进的股票不能被当作“已持有”享受缓冲。

若U_m数量变化，重新计算K和H。上期冻结持仓不在本期目标中仍进入退出流程，不能因“补足K”把它从真实账本删除；实际持有数量可以超过K，超额与冻结资产单列。

缓冲目标内也执行相同等权目标金额，所以减小名单切换不保证总成交额下降。

## 8. 原始价格账本

主账本含：

    positions: security_id, quantity, sellable_quantity, cost_basis_optional, eligibility_flag
    cash_available
    receivables: event_id, asset_type, quantity_or_cash, due_at, source
    trades: side, quantity, raw_price, notional, fee, reason, event_at
    corporate_action_ledger
    marks: price, price_date, source, stale_days, adjustment_note
    NAV = cash_available + market_value(positions) + valued_receivables

主方案无借贷、无空头，负现金超容差应直接失败。默认分数股、无最低佣金与整手约束，记入简化说明。

### 8.1 公司行动

- 按登记日持仓确定权益，生效日反映权利，应收在支付/交付日前不可用于买入。
- 股份送转、拆并和证券转换同时改变数量与对应估值，不允许漏记一边。
- 原始价格账本收到现金分红后，不再额外应用复权收益。复权序列只用于标签和恒等式核验。
- 配股、合并、换股和退市兑付逐事件提供来源；未知比例或现金对价须调查，不按零值处理。
- 停牌期间发生除权除息时，沿用旧价格必须作有依据的事件调整；不能既保留除息前旧价又把分红额计入资产，虚增净值。

### 8.2 每个调仓事件的顺序

1. 应用到该时点已经生效的事件、权利和现金到账；明确事件与开盘的先后。
2. 按本次可得开盘价或合规估值标记所有旧持仓，得到V_minus。
3. 读取信号时已经固定的目标名单；计算每只目标费前金额V_minus/K，其他目标为0。
4. 逐股计算需要减少的持仓。卖出数量还受实际可卖数量及历史交易规则约束；允许卖出时按原始开盘价卖出并扣卖出费用，未能卖出部分留存并记录原因。普通月度旧持仓之外，事件新交付股份的可卖日期也须核实。
5. 在卖出后的真实持仓上计算目标股票买入缺口。禁止买入者不生成成交，不用低排名股票替补。
6. 将允许买入的金额缺口记为D_i，D=sum(D_i)，当前可用现金为C。若D>0，统一缩放q=min(1, C/((1+c_buy)*D))，按q*D_i买入。零费用也必须满足现金约束。
7. 不把未成交股票的目标份额额外分给其他股票；保留实际现金。手续费可能使持仓偏离名义等权，按实际数量继续。
8. 同一证券在同一事件只允许一个净方向，不先卖后买回制造虚假换手。
9. 核对V_plus=V_minus-实际交易费用；除费用外不存在凭空损益。

步骤6的现金来自实际卖出与原现金，所以冻结持仓仍占用资金，不能再按全额V_minus投资新名单。费前目标并非承诺费后严格等权，实际偏离必须输出。

### 8.3 交易方向限制

停牌、无开盘价、上限买不进、下限卖不出依数据合同处理。不能统一把“交易受限”解释为整只股票从数据中消失。

新买入受阻保留现金；旧持仓受阻保留数量和风险。旧持仓尚未卖出时，其资金不计入可用现金。以后何时重试：只在下次预定月度调仓事件重新按当时目标与权限决定，不在本协议之外每日追单。

主规则依赖来源提供的历史限制，且是保守开盘模拟，不代表逐笔排队与容量模型。

## 9. 估值、终点与收益归属

正常估值使用当时有效原始价格。无新价格时可使用最后可得、并已按必要公司行动调整的价格暂估，必须记录price_date、stale_days和原因。

退市、换股、长期停牌或无法核实后继资产的终值单列。暂估可用于过程诊断；正式全期绩效必须说明终值证据，未解决时暂停受影响完整结果。

设某月标签入口开盘调仓前资产为V_minus_m，下一次入口开盘、下一轮交易前资产为V_minus_next：

    net_return_m = V_minus_next / V_minus_m - 1

该收益包含m期初交易费用，不包含next期初费用。正式测试的每个模型、策略和成本情景在首个测试信号的进入开盘从相同全部现金开始，计入首期买入费，不承接验证期实际持仓。验证组合如展示，应单独起账，不能把验证与测试拼成一条从未重置却又宣称测试从现金起步的曲线。

最后一个测试信号的标签退出开盘只估值，不再构造下期新组合。主结果不额外假定全部持仓强制清算，标明“期末按市值计量”；若研究清算成本，应另列有来源的成交方案。

月度最大回撤使用初始净值1和连续月度期末净值；若提供日度回撤，单独命名并说明价格观测频率，不能将两者混用。

## 10. 成本、换手与反事实

每个费率情景独立重放。买卖两侧各按实际成交额收费，单位bp转换为bp/10000。

    B_m = actual_buy_notional / V_minus_m
    S_m = actual_sell_notional / V_minus_m
    turnover_two_sided_m = B_m + S_m
    turnover_one_sided_convention_m = (B_m + S_m) / 2
    cost_ratio_m = buy_fee + sell_fee, divided by V_minus_m

例如卖出资产50%、买入50%，双边换手为100%，按每侧10bp收费时本次比例费用为0.1%。不要在单边换手上直接乘每侧费率，漏掉一半成本。

0bp账本是无交易费反事实，仍保留相同的成交限制和公司行动。非零费用会改变现金和路径：

- “实际支付费用合计”与“0bp和非零费用的期末净值差”分别报告。
- 净值差包含资金路径与复利效应，不必等于费用金额简单相加。
- 不能从0bp固定持仓路径扣一条费用序列，冒充独立净值回测。

成本临界值只按已设费率网格描述；若曲线在网格内多次交叉，展示完整曲线，不强行宣布唯一临界值。需要插值时另标近似，不能推断曲线必然线性。

### 同池等权基准

ID为POOL_EW，目标数量K=N，即信号日三特征共同池全部股票等权，执行相同日历、成本、买卖限制、事件和估值规则。与策略共享数据问题，不能用事后完整成分替代。

历史均值预测基准与实际同池等权组合不是同一对象：前者由训练标签的历史统计形成一个预测常数，后者有持仓、现金、费用和交易约束。

## 11. 绩效公式与命名

用T个完整月持有期的净收益r_m：

    NAV_0 = 1
    NAV_T = product(1 + r_m)
    CAGR = NAV_T^(12/T) - 1
    annual_volatility = sample_std(r_m, ddof=1) * sqrt(12)
    drawdown_m = NAV_m / max(NAV_0,...,NAV_m) - 1
    MDD_monthly = min(drawdown_m)
    active_m = strategy_net_m - benchmark_net_m
    tracking_error = sample_std(active_m, ddof=1) * sqrt(12)
    IR = mean(active_m) / sample_std(active_m, ddof=1) * sqrt(12)
    relative_NAV_m = strategy_NAV_m / benchmark_NAV_m

相对净值不是可直接买入的独立账户，主动收益算术和也不是相对净值。报告CAGR差、月均主动收益和相对净值时分别定义。

若净资产非正、收益低于-100%或零分母，先核查并如实记录；不截断到合法范围继续。

标准夏普需要同频无风险收益。主方案现金收益为0，不具备可靠Rf时仅报“零基准收益/波动比”，不将其直接称为标准夏普。

## 12. 配对推断与多重检验

P1、P2的d_m为月度Rank IC差；P3、P4的d_m为10bp情景月度净收益差。所有差都按相同月份配对，报告T。

主检验使用截距均值模型的Newey–West/HAC，L=4、Bartlett权重、无额外小样本缩放：

    dbar = mean(d_m)
    gamma_l = sum((d_m-dbar)*(d_(m-l)-dbar), m=l+1..T) / T
    var(dbar) = [gamma_0 + 2*sum((1-l/(L+1))*gamma_l, l=1..L)] / T
    SE = sqrt(var(dbar))
    z = dbar / SE
    95% CI = dbar +/- 1.95996398454 * SE
    p = 2 * (1 - NormalCDF(abs(z)))

这是渐近近似，不宣称36个月样本提供精确分布。SE为零、数值非正或样本不完整时诊断并标NA，不能硬给显著性。

四项主要p值使用Holm调整，家族固定为4：

    对可计算p值升序排列p_(j)
    若有未完成检验，仅在调整计算内部将其占位为1，并保留家族大小4
    adjusted_p_(j) = min(1, max_{k<=j}[(4-k+1)*p_(k)])
    原始结果中的未完成检验仍显示NA及原因

不能把未做检验的占位1写成实际统计p值。原始与调整值都保留，不把调后不显著改述为“基本显著”。

### 区间稳健性

对完整连续配对差序列采用非循环移动分块bootstrap：

1. 取全部长度6的连续块，起点1到T-5。
2. 有放回抽取ceil(T/6)个块，按块拼接后截到T个月。
3. 同次抽样保留全部相关模型/策略月份配对，重复2000次。
4. 取均值差分布2.5%和97.5%分位，种子20261116。

该bootstrap用于区间稳健性，不从其结果和HAC中挑更小p。检验缺少月历时不得把间隔月份拼成连续块。

## 13. 稳健性协议

### 13.1 分期

逐年报告有效月数、IC、收益和风险。只有12个月的年度统计以描述为主，不用“每年都显著”作为统一门槛。展示月度轨迹，避免净值终点掩盖近期优势消失。

### 13.2 流动性子样本

过去20个交易日含信号日的成交额均值，必须区分真实停牌零成交与来源缺失。根据当月可得值剔除底部20%，重建池并按相同年度训练更新、冻结参数和组合规则重跑。不是事后只删除亏损小盘股。

这是不同投资域的敏感性，不和主池结果当成同样本因果比较；不在该子样本重新搜索更好参数。

### 13.3 得分中性化

每个信号月对各主方法的得分分别回归历史行业K-1哑变量与log市值，保留截距，取残差并标准化。统一方法、同一池，检查行业均值、规模线性相关、残差标准差和矩阵秩。

控制只针对该模型写明的线性暴露；不表示组合行业权重中性，也不清除一切风险。中性化得分仅用于排序/组合；收益预测MSE继续使用原始预测，不能把单位已变的残差分数当收益率。

## 14. 必须通过的实现案例

以下是后续独立测试的最小集合，金额与结果应事先手算：

| 案例 | 必须成立 |
| --- | --- |
| 零成本、无事件、无价格变化 | 除现金/持仓转换外NAV不变 |
| 单股票上涨10%、全部持有 | 无费用条件下NAV上涨10% |
| 买入含费导致现金不足 | 买入缺口按包含费用的可用资金比例缩放，现金不负 |
| 卖出受阻且计划新买 | 冻结持仓保留，新买只能使用实际现金 |
| 新买受阻 | 不填入其他股票，保留资金 |
| 名单不变但两股涨幅不同 | 再等权可产生实际换手 |
| 前20%→前21%的旧持仓 | 普通目标可退出，缓冲按实际旧持仓与前30%规则保留 |
| 缓冲保留数超过新K | 按本期排名裁剪，不随机删除 |
| 首次调仓与最后退出端点 | 首次费用计入首期，末端不多扣下一轮调仓费 |
| 现金分红、拆股、证券转换 | 数量/应收/现金与原价对应，无重复分红或凭空损益 |
| 停牌期间除息 | 估值与权利调整一致，不用除息前旧价加现金虚增NAV |
| 持仓退出但终值不明 | 问题单列，全期绩效暂停，不删股 |
| 费用为10bp、双边换手100% | 比例费用为0.1% |
| 两个模型月份对不上 | 配对检查失败，不直接减汇总指标 |
| 常数预测与完全相同模型 | IC或差异检验的退化情况显式处理，不产生无穷ICIR |
| 正式测试参数变化 | 哈希差异可见，不能写入原冻结run |

## 15. 必须保存的中间证据

    transformed_features.parquet
    annual_fit_manifest.json
    validation_candidates.parquet
    selected_hyperparameters.json
    predictions.parquet
    target_positions.parquet
    trade_attempts.parquet
    executed_trades.parquet
    positions_and_cash.parquet
    corporate_action_ledger.parquet
    valuation_marks.parquet
    monthly_returns.parquet
    metrics.parquet
    paired_monthly_differences.parquet
    primary_tests.parquet
    unresolved_issues.csv

每个结果带run_id、对应配置/输入/代码哈希和证据等级。没有生成的文件不在README中伪称已经存在。
