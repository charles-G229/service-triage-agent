<!-- 来源：ChatGPT 对话「01｜LLM 基础与模型协议」中的完整阶段总结正文。
原消息：https://chatgpt.com/c/6b05515b-5238-83ec-b270-243682ef5225
消息 ID：74001eb7-f9a5-492f-89f8-8859d42fbc05
导入说明：生成文件的下载引用不可读取，本文件保存对话中的总结正文。原总结学习状态保留在日期标注的阶段记录中，当前接续信息于 2026-12-01 更新。
-->

# 01｜LLM 基础与模型协议 — 阶段学习总结

> 2026-12-01 更新。本文知识总结来自 2026-11-29 的阶段记录。整体路线见[学习计划](LEARNING_PLAN.md)，最新工程证据见[进度记录](PROGRESS.md)。基础调用、多轮消息、流式输出和工具错误回传已完成本地真实验证。当前进入 LangGraph 与 ChatDeepSeek 应用实践，结构化输出及剩余可靠性能力在框架项目中继续完成。

## 1. 学习目标与定位

面向 Python AI Agent Engineer 求职，兼顾长期 Agent Systems Engineer 发展。

重点掌握 LLM 核心原理、推理机制、上下文管理及模型交互协议。不以模型训练、算法研究和底层推理优化为主要目标。

---

## 2. LLM 基础

| 知识点 | 核心内容 |
|---|---|
| Token | Tokenizer 对文本进行切分得到的基本单位，与单词不存在固定对应关系 |
| Token ID | Token 在词表中的整数编号 |
| Tokenization | 将原始文本转换为 Token ID 序列 |
| Embedding | 将 Token ID 映射为固定维度的可学习向量 |
| Embedding Matrix | 形状为 `[Vocabulary Size, Embedding Dimension]`，通过索引获取向量 |
| Next Token Prediction | 根据已有上下文预测下一个 Token 的概率分布 |
| Hidden States | 模型各层处理过程中产生的中间特征表示 |
| Training | 前向计算、Loss 计算、反向传播、参数更新 |
| Inference | 使用已训练参数执行前向计算并生成结果 |
| Pre-training | 大规模数据预训练 |
| SFT | 监督微调，增强指令遵循能力 |
| RLHF | 利用人类偏好反馈优化模型行为 |

关键认知：

- 同一个 Token ID 在相同模型参数下，对应相同的初始 Embedding。
- Embedding 维度由模型架构决定，具体数值通过训练获得。
- 初始 Embedding 不等于经过 Transformer 处理后的上下文表示。
- 模型参数在正常推理过程中保持不变。

---

## 3. Transformer 架构

Transformer 是一种基于 Attention 机制的深度神经网络架构。

主要架构类型：

| 类型 | 特点 | 代表模型 |
|---|---|---|
| Encoder-only | 双向上下文表示 | BERT |
| Encoder-Decoder | 输入编码与输出生成 | T5 |
| Decoder-only | 因果注意力与自回归生成 | GPT 系列 |

### 3.1 整体数据流

```text
Text
  ↓
Tokenizer
  ↓
Token IDs
  ↓
Embedding
  ↓
Transformer Block × N
  ↓
Final Norm
  ↓
LM Head
  ↓
Logits
  ↓
Decoding / Sampling
  ↓
Next Token
```

### 3.2 Transformer Block

以现代 LLM 常见的 Pre-Norm 架构为例：

```text
Input X
   │
  Norm
   │
Self-Attention
   │
Residual Add ← X
   │
   H
   │
  Norm
   │
  FFN
   │
Residual Add ← H
   │
Output Y
```

计算公式：

$$
H=X+Attention(Norm(X))
$$

$$
Y=H+FFN(Norm(H))
$$

| 组件 | 核心职责 |
|---|---|
| Self-Attention | Token 之间的信息交互 |
| FFN | 对每个 Token 独立进行非线性特征变换 |
| Residual Connection | 提供原始信息和梯度的直接传递路径 |
| Normalization | 稳定特征数值分布，改善训练和优化 |

多个 Block 通常具有独立参数，基于上一层输出逐层进行信息交互与特征变换。

### 3.3 Residual Connection

$$
Y=X+F(X)
$$

$$
\frac{\partial Y}{\partial X}
=I+\frac{\partial F(X)}{\partial X}
$$

核心作用：

- 在已有表示基础上学习增量。
- 提供不经过计算分支的直接梯度传播路径。
- 缓解深层网络梯度消失及优化困难。

### 3.4 Normalization

LayerNorm 通常针对每个 Token 的特征维度独立计算：

$$
y_i=\frac{x_i-\mu}{\sqrt{\sigma^2+\epsilon}}
$$

实际 LayerNorm 通常还包含可学习的缩放与偏移参数。

| 架构 | 执行顺序 |
|---|---|
| Pre-Norm | Norm → 子层计算 → Residual Add |
| Post-Norm | 子层计算 → Residual Add → Norm |

归一化并非将所有数值限制在固定区间。

---

## 4. Self-Attention

### 4.1 Q、K、V

$$
Q=XW_Q,\quad K=XW_K,\quad V=XW_V
$$

| 向量 | 职责 |
|---|---|
| Query | 查询特征 |
| Key | 匹配特征 |
| Value | 实际参与信息聚合的表示 |

同一层中，各 Token 共享投影参数。

Q、K 与 V 分离，使模型能够分别学习信息匹配方式和信息表示方式。

### 4.2 完整计算公式

$$
Attention(Q,K,V)=
Softmax\left(
\frac{QK^T}{\sqrt{d_k}}+M
\right)V
$$

执行过程：

```text
Input X
  ↓
Q、K、V 线性投影
  ↓
QKᵀ：计算匹配分数
  ↓
Scaling：缩放
  ↓
Causal Mask：屏蔽未来位置
  ↓
Softmax：计算注意力权重
  ↓
Weights × V：信息聚合
  ↓
Attention Output
```

### 4.3 核心机制

| 机制 | 作用 |
|---|---|
| Dot Product | 计算 Q、K 在学习得到的特征空间中的匹配程度 |
| Transpose | 将 K 转置，实现所有 Q、K 的批量点积 |
| Scaling | 除以 $\sqrt{d_k}$，控制点积尺度，缓解 Softmax 饱和 |
| Softmax | 将匹配分数转换为归一化权重 |
| Value Aggregation | 按注意力权重对 V 进行加权求和 |
| Causal Mask | 禁止当前位置访问未来 Token，避免信息泄漏 |

Softmax：

$$
Softmax(x_i)=\frac{e^{x_i}}{\sum_j e^{x_j}}
$$

Causal Mask：

```text
      A B C D
A     1 0 0 0
B     1 1 0 0
C     1 1 1 0
D     1 1 1 1
```

禁止访问位置的 Score 设置为负无穷，经过 Softmax 后权重为 0。

### 4.4 计算维度与复杂度

假设序列长度为 $T$，Q、K 维度为 $d_k$，V 维度为 $d_v$：

$$
Q:[T,d_k]
$$

$$
K^T:[d_k,T]
$$

$$
Scores:[T,T]
$$

$$
V:[T,d_v]
$$

$$
Output:[T,d_v]
$$

标准全量 Attention 的计算复杂度随序列长度呈平方增长。显式 Score 矩阵的空间复杂度为 $O(T^2)$。

---

## 5. Positional Encoding 与 RoPE

### 5.1 位置编码

Token Embedding 提供内容表示，位置编码提供位置信息。

普通线性投影不会自动将矩阵行号转换为位置特征。

| 类型 | 核心机制 |
|---|---|
| Absolute Positional Encoding | 编码 Token 的绝对位置 |
| Relative Positional Encoding | 编码 Token 之间的相对位置关系 |
| RoPE | 通过旋转 Q、K，使 Attention 点积体现相对位置 |

传统加法式绝对位置编码：

$$
X_i=E_i+P_i
$$

### 5.2 RoPE

Rotary Position Embedding，旋转位置编码。

核心机制：

- 将 Q、K 的旋转维度两两分组。
- 每个二维组使用不同旋转频率。
- 根据 Token 位置旋转 Q、K。
- V 不直接进行旋转。
- 通过改变 Attention Score，间接影响最终输出。

二维旋转矩阵：

$$
R(\theta)=
\begin{bmatrix}
\cos\theta&-\sin\theta\\
\sin\theta&\cos\theta
\end{bmatrix}
$$

旋转频率：

$$
\omega_i=base^{-2i/d}
$$

旋转角度：

$$
\theta_{m,i}=m\omega_i
$$

相对位置性质：

$$
(R(m\omega_i)q)^T(R(n\omega_i)k)
=q^TR((n-m)\omega_i)k
$$

关键认知：

- 维度分组 index 决定频率，不代表 Token 距离。
- 高频对短距离位置变化更加敏感。
- 低频具有更长旋转周期。
- 多频率组合提供多尺度位置表示。
- 频率递减属于设计选择，并非唯一可行方案。
- RoPE 的相对位置性质不代表模型可以无限扩展上下文。

RoPE Scaling、NTK、YaRN 暂不深入。

---

## 6. Multi-Head Attention

### 6.1 核心机制

多个 Attention Head 使用不同的投影参数，并行学习不同的信息关联模式。

每个 Head 处理完整 Token 序列，而不是将 Token 序列分割。

标准设计：

$$
d_h=\frac{D}{H}
$$

其中：

- $D$：模型隐藏维度。
- $H$：Head 数量。
- $d_h$：每个 Head 的特征维度。

### 6.2 完整张量数据流

符号定义：

| 符号 | 含义 |
|---|---|
| B | Batch Size |
| T | Sequence Length |
| D | Hidden Dimension |
| H | Head 数量 |
| $d_h$ | Head Dimension |

```text
Input X
[B,T,D]
    ↓
Q、K、V Projection
[B,T,D]
    ↓
Reshape
[B,T,H,d_h]
    ↓
Transpose
[B,H,T,d_h]
    ↓
QKᵀ
[B,H,T,T]
    ↓
Scaling + Mask + Softmax
[B,H,T,T]
    ↓
Weights × V
[B,H,T,d_h]
    ↓
Transpose
[B,T,H,d_h]
    ↓
Concat
[B,T,D]
    ↓
Output Projection (W_O)
[B,T,D]
```

单个 Head 的输出：

$$
[B,T,d_h]
$$

全部 Head 的输出集合：

$$
[B,H,T,d_h]
$$

### 6.3 Concat 与输出投影

$$
Output=Concat(O_1,\ldots,O_H)W_O
$$

- Concat：沿特征维度拼接同一个 Token 在不同 Head 中的输出，无可学习参数。
- $W_O$：通过可学习的线性变换融合不同 Head 的特征，并映射回模型隐藏维度。

### 6.4 MHA、GQA、MQA

以 32 个 Query Head 为例：

| 架构 | Query Head | KV Head | 特点 |
|---|---:|---:|---|
| MHA | 32 | 32 | 每个 Q Head 独立拥有 KV |
| GQA | 32 | 8 | 多个 Q Head 分组共享 KV |
| MQA | 32 | 1 | 所有 Q Head 共享一组 KV |

GQA、MQA 通过减少 KV Head 数量，降低 KV Cache 显存占用及内存访问压力。

---

## 7. LLM 推理与文本生成

### 7.1 Autoregressive Generation

自回归生成：根据已有上下文预测下一个 Token，将生成结果追加到上下文，循环执行。

$$
P(x_1,\ldots,x_n)=
\prod_{t=1}^{n}P(x_t\mid x_1,\ldots,x_{t-1})
$$

常见停止条件：EOS、Stop Sequence、最大生成 Token 数量。

### 7.2 LM Head 与 Logits

LM Head 将 Hidden States 映射到词表空间。

$$
Logits=hW_{lm}+b
$$

其中：

$$
W_{lm}:[D,VocabSize]
$$

Logits 是每个候选 Token 的原始预测分数，不是词频，也不是概率。

| Softmax 场景 | 归一化对象 | 用途 |
|---|---|---|
| Attention | Key 位置 | 生成注意力权重 |
| LM Head 输出 | 词表候选 Token | 生成预测概率分布 |

### 7.3 Decoding 与 Sampling

| 策略 | 核心机制 |
|---|---|
| Greedy Decoding | 选择当前概率最高的 Token |
| Random Sampling | 按概率分布随机采样 |
| Temperature | 调整概率分布的尖锐程度 |
| Top-k | 保留概率最高的 K 个候选 Token |
| Top-p | 保留累计概率达到阈值的最小候选集合 |

Temperature：

$$
P=Softmax\left(\frac{Logits}{Temperature}\right)
$$

- 低 Temperature：分布更尖锐。
- 高 Temperature：分布更平缓。
- Top-k：固定候选数量。
- Top-p：动态候选数量。

常见执行顺序：

```text
Logits
  ↓
Temperature Scaling
  ↓
候选过滤（Top-k / Top-p）
  ↓
概率归一化
  ↓
Sampling
  ↓
Next Token
```

具体参数处理顺序取决于推理框架。

采样参数只能控制生成行为，不能保证事实正确性、结构正确性或工具调用安全性。

---

## 8. Prefill、Decode、KV Cache

### 8.1 Prefill 与 Decode

| 对比 | Prefill | Decode |
|---|---|---|
| 阶段 | 输入预填充 | 自回归生成 |
| 输入 | 完整 Prompt | 最新生成的 Token |
| 计算方式 | 多个位置并行计算 | 通常逐 Token 推进 |
| Transformer | 完整执行各层 | 完整执行各层 |
| KV Cache | 建立缓存 | 读取并追加缓存 |
| 主要性能指标 | TTFT | TPOT |

Prefill 最后一个位置的 Logits 用于选择第一个生成 Token。

### 8.2 KV Cache

缓存历史 Token 在各 Transformer Block 中产生的 Key、Value。

核心特点：

- 每个 Transformer Block 具有逻辑上独立的 KV Cache。
- 不需要缓存历史 Q 和 Attention Score。
- 当前 Token 仍需经过全部 Transformer Block。
- 当前 Q 与历史及当前 K 计算 Attention。
- 使用历史及当前 V 完成信息聚合。
- 通常存储于 GPU 显存。

KV Cache 利用因果注意力下历史 Token 表示不受未来 Token 影响的性质，避免重复计算历史序列。

本质：**空间换时间。**

### 8.3 完整推理流程

```text
Prompt
  ↓
Tokenizer
  ↓
Prefill
  ├── 完整 Transformer 前向计算
  ├── 建立各层 KV Cache
  └── 生成第一个 Token
  ↓
Decode Loop
  ├── 输入最新 Token
  ├── 逐层读取和更新 KV Cache
  ├── LM Head
  ├── Logits
  └── Sampling
  ↓
满足停止条件
  ↓
Response
```

### 8.4 性能指标

| 指标 | 含义 |
|---|---|
| TTFT | Time To First Token，首 Token 延迟 |
| TPOT | Time Per Output Token，平均输出 Token 耗时 |
| Throughput | 单位时间的 Token 处理量 |
| KV Cache Memory | KV 缓存占用空间 |
| Batch Size | 一次批量计算的样本数量 |
| Continuous Batching | 推理过程中动态加入和移除请求的批处理机制 |

---

## 9. Context Window 与 Token Budget

### 9.1 Context Window

模型一次推理可使用的上下文容量上限。

通常满足：

$$
InputTokens+OutputTokens\leq ContextWindow
$$

上下文来源：

- System / Developer Instructions
- Conversation History
- Current User Query
- RAG Context
- Tool Definitions
- Tool Results
- Structured State 中需要注入模型的信息

Context Window 与 Max Output Tokens 是不同限制，具体取决于模型 API。

### 9.2 Token Budget

在有限上下文容量下，合理分配不同信息来源的 Token 预算。

$$
InputBudget=
ContextWindow-OutputReserve-SafetyMargin
$$

核心原则：优先级分配、动态预算调整、预留输出空间。

### 9.3 Context Overflow

优先在调用模型前进行 Preflight Check。

```text
构建候选上下文
    ↓
统计或估算 Token
    ↓
检查预算
    ↓
超限则过滤 / 压缩 / 淘汰
    ↓
重新检查
    ↓
调用 LLM
```

同时处理 API 返回的 Context Length Exceeded 异常，必要时重新压缩并有限重试。

---

## 10. Context Management

核心目标：在有限上下文容量中保留完成当前任务所需的信息。

| 机制 | 职责 | 局限或注意事项 |
|---|---|---|
| Sliding Window | 保留近期原始消息 | 无法判断历史信息的重要性 |
| Summarization | 压缩较早的历史 | 可能出现信息遗漏与失真 |
| Compression | 减少上下文 Token 消耗 | 需要保护关键信息 |
| Truncation | 截断超长内容 | 可能破坏语义或消息协议 |
| Eviction | 淘汰不再需要的信息 | 需要合理淘汰策略 |
| Structured State | 精确保留业务参数和执行状态 | 需要明确的 Schema 和状态更新机制 |
| Historical Retrieval | 按需找回历史信息 | 依赖检索准确性 |
| Token Budget | 控制上下文容量 | 需要动态分配 |

### 10.1 信息存储策略

| 信息类型 | 推荐方式 |
|---|---|
| 最近对话 | Sliding Window |
| 较早历史 | Summarization |
| 精确业务参数 | Structured State |
| 工作流执行进度 | Workflow State |
| 完整历史记录 | External Storage + Retrieval |
| 大型知识文档 | Knowledge Base + Retrieval |

重要 ID、精确金额、时间戳、用户确认参数和工作流状态，不应只依赖自然语言摘要。

### 10.2 历史摘要内容

- Task Goal：任务目标。
- Constraints：任务约束。
- Key Facts：关键事实。
- Decisions：已确认决策。
- Pending Actions：待完成任务。

---

## 11. Context Engineering

### 11.1 与 Prompt Engineering 的区别

| 概念 | 核心职责 |
|---|---|
| Prompt Engineering | 设计有效的任务指令、约束和输出要求 |
| Context Engineering | 获取、筛选、组织和管理模型完成任务所需的完整上下文 |
| Context Management | 管理上下文生命周期及容量 |
| Context Builder | 负责协调上下文构建的工程组件或职责 |

上述术语采用 Agent 工程中的实用划分，并非行业统一的软件模块规范。

### 11.2 Context Builder

主要工程职责：

| 职责 | 说明 |
|---|---|
| Context Collection | 收集不同来源的信息 |
| Context Selection | 筛选当前任务需要的信息 |
| Token Budget Management | 控制上下文容量 |
| Context Assembly | 按模型 API 协议组装请求 |
| Budget Validation | 校验最终请求预算 |

整体数据流：

```text
Context Sources
    ├── System Instructions
    ├── Recent History
    ├── Historical Summary
    ├── Structured State
    ├── Retrieved Context
    ├── Tool Definitions
    └── Current User Query
             ↓
       Context Builder
             ↓
       Collection
             ↓
       Selection
             ↓
       Budget Management
             ↓
       Assembly
             ↓
       Final Validation
             ↓
       LLM API
```

实际执行中可以迭代进行预算检查、筛选和组装。

### 11.3 Context Selection

主要筛选维度：

| 维度 | 含义 |
|---|---|
| Relevance | 与当前任务的相关性 |
| Priority | 信息重要程度 |
| Authority | 信息来源的可靠性 |
| Freshness | 信息的时效性 |

### 11.4 Context Assembly

将已经收集、筛选和整理的信息，按照模型 API 输入协议组织成请求数据结构。

概念性结构：

```python
request = {
    "messages": messages,
    "tools": tools,
    "temperature": 0.2,
    "max_tokens": 2000
}
```

常见消息角色：

| Role | 职责 |
|---|---|
| system | 系统指令 |
| developer | 开发者指令 |
| user | 用户消息 |
| assistant | 模型消息 |
| tool | 工具执行结果 |

工程注意事项：

- 保留消息角色、来源和顺序。
- 保留工具调用与工具结果的对应关系。
- Tool Definitions 通常通过独立 API 参数传递。
- 不应将不可信检索内容提升为高权限指令。
- Context Builder 不应承担业务决策和工作流状态修改职责。
- 具体状态更新与冲突处理策略由 Agent 架构和业务逻辑决定。

---

## 12. RAG 基础认知

RAG：Retrieval-Augmented Generation，检索增强生成。

在推理时从外部知识源获取相关信息，将其提供给 LLM 生成回答，无须因此修改模型参数。

```text
知识库构建：
Document → Parsing → Chunking → Embedding → Index

查询阶段：
User Query → Retrieval → Filtering / Reranking
           → Context Assembly → LLM Generation
```

RAG 与 Context Engineering 的关系：

- Retrieval：获取相关外部知识。
- Context Engineering：组织完整模型上下文。
- LLM：根据上下文生成结果。

本次总结时已建立 RAG 基础认知，完整开发按新计划的 Context、Memory 与 RAG 模块推进。

---

## 13. 2026-11-29 阶段学习进度与验收状态

| 模块 | 当前状态 |
|---|---|
| LLM 基础概念 | 已学习 |
| Transformer 整体架构 | 阶段验收通过 |
| Transformer Block | 阶段验收通过 |
| Self-Attention | 阶段验收通过 |
| Residual Connection | 阶段验收通过 |
| Positional Encoding / RoPE | 基本掌握 |
| MHA / GQA / MQA | 基本掌握 |
| Tensor Shape 与数据流 | 基本掌握 |
| Autoregressive Generation | 已学习 |
| Logits / Sampling | 已学习 |
| Temperature / Top-k / Top-p | 基本掌握 |
| Prefill / Decode | 基本掌握 |
| KV Cache | 基本掌握 |
| Context Window / Token Budget | 基本掌握 |
| Context Management | 基本掌握 |
| Context Engineering | 基本掌握 |
| Context Builder / Selection / Assembly | 基本掌握 |
| RAG | 基础概念已介绍 |
| Python Model API / SDK | 尚未正式学习 |
| Streaming / SSE | 尚未正式学习 |
| Function Calling | 尚未正式学习 |
| Structured Output | 尚未正式学习 |

**阶段结论：LLM 核心架构、推理机制、上下文管理相关理论学习已基本完成。**

Transformer 部分已经进行了多轮开放式问答和面试题复习；推理与上下文部分完成了过程性理解检查，但尚未进行独立的综合面试验收。

---

## 14. 模型交互工程计划

2026-12-01 对齐后的承接方式为已有协议参考实现加 ChatDeepSeek/LangGraph 应用。下表保留专题能力范围，基础调用、Messages、Streaming 与工具错误恢复已有实际证据，后续结构化输出和可靠性工程随框架应用推进。

| 顺序 | 学习内容 | 目标 |
|---|---|---|
| 1 | Model API / Python SDK | 理解请求响应及基本模型调用 |
| 2 | Messages Protocol | 理解角色、消息结构和多轮对话 |
| 3 | Streaming / SSE | 掌握流式响应机制 |
| 4 | Function Calling | 掌握工具定义、调用请求及结果回传协议 |
| 5 | Structured Output | 掌握 JSON Schema、Pydantic 与结构化输出 |
| 6 | API Reliability | Timeout、Retry、异常处理 |
| 7 | 模型交互综合验收 | 结合已有协议记录与框架应用，完成真实调用与失败分析 |
| 8 | 综合面试验收 | 完成当前专题收尾 |

### 暂不深入的内容

- Transformer 训练算法及复杂数学推导。
- 手写 Attention / RoPE 算子。
- RoPE Scaling、NTK、YaRN。
- FlashAttention、CUDA Kernel。
- 推理引擎底层调度及显存管理。
- 自研完整 Agent Runtime。LangGraph 和 RAG 工程实践由主项目继续承接。

---

## 15. 学习过程调整与经验

后续教学与学习应遵循：

1. 按当前确认的项目路线推进，已学习内容通过工程验收，剩余能力随项目需求补齐。
2. 先解释新概念及符号，再进行机制分析。
3. 小步快跑，每次聚焦一个核心机制，保留讨论空间。
4. 数据流优先采用公式、Tensor Shape 和代码表达，避免模糊描述。
5. 先学后考，禁止提前考察未学习内容。
6. 不重复检查已经掌握的简单知识，不进行低价值的机械问答。
7. 面试题按 P0、P1、P2 分级，采用开放式问答。
8. 技术深度服从近期 Python AI Agent Engineer 求职目标。
9. 不将知识介绍等同于真正掌握，不将理论完成等同于工程能力完成。

**当前模型协议学习已有真实工程记录，后续重点是将这些能力用于 ChatDeepSeek 与 LangGraph 应用，并验证结果质量和失败处理。**
