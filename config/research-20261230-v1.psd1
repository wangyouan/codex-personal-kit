@{
    # Only delegate.py role preferences. No credentials, grants or device permissions.
    Public = @{
        execute       = @('xmu-m4')
        code          = @('xmu-m4')
        data          = @('xmu-m4')
        organize      = @('xmu-glm')
        extract       = @('xmu-glm')
        bulk          = @('xmu-deepseek', 'xmu-kimi-flash', 'ollama')
        writing       = @('xmu-glm')
        email         = @('xmu-glm')
        check         = @('xmu-m4', 'xmu-glm', 'agy-helium')
        'code-review' = @('agy-helium', 'xmu-m4')
        review        = @('agy-neon', 'xmu-m4')
        theory        = @('agy-neon', 'xmu-m4')
        english       = @('agy-neon')
    }
    Guidance = @'
## 研究项目近期分工（20261230-v1）

- 各研究项目按 `research-orchestrator` 拆分。以下临时偏好优先于旧的模型顺序和逐项查账说明，等用户另行通知再调整。Codex 负责组织、关键科研判断、质量复核和最终验收。遵守各项目限制、设备授权和本机停用规则，不用显式名单或其他入口绕过。
- 仅限已审核可公开或合成的任务，在本机已有授权且仅免费保护有效时，优先用 SCNet-Max 做可独立验收的代码、测试和公开资料结构化，用 GLM-5.3-Flash 做低风险分类整理。需要工具时按原规则考虑 AMD OpenCode。未公开材料不送 SCNet，敏感或受限材料遵循原有更严限制。
- 厦大是另一主力。复杂编程、数据和通用执行用 M4，整理提取用 GLM-5.4，批量摘录用厦大 Flash。普通未公开任务只在本机 `routine` 授权内委派。常规中英文写作优先由 Codex 完成。其他外派从简。
- Antigravity（AGY）仅用于确有需要的研究讨论、复杂判断、独立审查或不同观点。普通英文任务不派 `english`，只在需要另一种英文表达观点时用此角色。正式复核使用审核角色，有前序模型时传实际来源给 `--independent-of`，继续排除同平台和同家族。无合格渠道就由 Codex 据原始证据核验并说明独立复核缺口。
- 额度由用户统一分配并在将尽时通知。任何具体进程均不主动查余额、探测额度、逐任务统计或汇报用量及花费，不设额外余量门槛。日常验收看结果、证据与错误状态，不另跑 `--check`、`status` 或查控制台。仅在用户另行要求管理审计时查账。
- 保留仅免费开关、授权期限、内置预留结算、回执校验和审计记录。收费风险、保护失效或不确定时停用该入口。SCNet 失败不重发、不切付费或自动转派。常规调用按实际错误和原规则处理，其余可独立完成的工作继续。
'@
}
