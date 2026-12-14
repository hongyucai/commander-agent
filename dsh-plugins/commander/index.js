/**
 * DSH Host 插件：把指挥官智能体暴露为 5 个模型工具。
 *
 * 设计取舍：
 * - 不在插件里重写判断逻辑，只做“进程桥 + 结果渲染”；
 * - 所有证据、阈值、置信度都在 Python 内核里，DSH 换版本不影响判断；
 * - 工具默认不生成主动推送，避免一次对话里重复打扰；需要时显式 push: true。
 */
import { execFile } from 'node:child_process'
import { existsSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { promisify } from 'node:util'

const execFileAsync = promisify(execFile)

const VERDICT_LABEL = {
  go: '✅ 走',
  conditional: '🟡 条件走',
  no_go: '⛔ 不走',
  hold: '⏸️ 待验证',
}

const OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: ['text'],
  properties: {
    text: { type: 'string' },
    decision_id: { type: 'string' },
    verdict: { type: 'string' },
    human_gate: { type: 'boolean' },
  },
}

const OUTPUT = {
  schema: OUTPUT_SCHEMA,
  render: (_args, value) => [{ type: 'text', text: value.text }],
}

function renderCard(result) {
  const direction = result?.direction || {}
  const dialectic = direction.dialectic || {}
  const label = VERDICT_LABEL[direction.verdict] || direction.verdict || '判断'
  const lines = []
  lines.push(`${label}｜${direction.question || ''}`)
  lines.push('')
  lines.push(direction.one_liner || '')
  lines.push('')
  if (direction.rationale?.length) {
    lines.push('**为什么**')
    for (const line of direction.rationale.slice(0, 4)) lines.push(`- ${line}`)
    lines.push('')
  }
  if (dialectic.thesis) {
    lines.push('**辩证判断**')
    lines.push(`- ${dialectic.thesis}`)
    lines.push(`- ${dialectic.antithesis}`)
    lines.push(`- ${dialectic.synthesis}`)
    lines.push(`- ${dialectic.principal_contradiction}`)
    lines.push('')
  }
  if (direction.next_actions?.length) {
    lines.push('**下一步**')
    for (const action of direction.next_actions.slice(0, 3)) {
      lines.push(`- ${action.action}｜${action.owner}｜${action.due_days} 天内`)
    }
    lines.push('')
  }
  if (direction.kill_criteria?.length) {
    lines.push('**停手线**')
    for (const item of direction.kill_criteria.slice(0, 3)) lines.push(`- ⛔ ${item}`)
    lines.push('')
  }
  if (direction.dissent) lines.push(`**最强反方**：${direction.dissent}`)
  if (direction.unknowns?.length) {
    lines.push(`**还不知道**：${direction.unknowns.slice(0, 3).join('；')}`)
  }
  if (direction.human_gate) {
    lines.push('')
    lines.push(`🔐 **需要人工签字**：${direction.gate_reason || '不可逆动作'}`)
  }
  lines.push('')
  lines.push(`_方向卡 ${direction.id || ''}｜证据 ${direction.evidence_count ?? 0} 条 / 来源 ${direction.source_diversity ?? 0} 个 / 置信度 ${Math.round((direction.confidence || 0) * 100)}% / 复盘 ${String(direction.review_at || '').slice(0, 10)}_`)
  lines.push(`_路径：${(result.path || []).join(' → ')}_`)
  return lines.join('\n')
}

function renderStatus(status) {
  const counts = status.counts || {}
  const calibration = status.calibration || {}
  const lines = [
    `🧭 ${status.title || status.profile}（${status.profile}）`,
    `北极星：${status.north_star || ''}`,
    `账本：${Object.entries(counts).map(([key, value]) => `${key} ${value}`).join('｜')}`,
    `待复核信念：${status.stale_beliefs ?? 0} 条`,
  ]
  if (calibration.n) {
    lines.push(`校准：${calibration.n} 次复盘，命中率 ${Math.round((calibration.hit_rate || 0) * 100)}%`)
  } else {
    lines.push('校准：暂无复盘样本')
  }
  const latest = status.latest?.[0]
  if (latest) lines.push(`最近方向：${latest.one_liner || latest.question}`)
  return lines.join('\n')
}

export const name = 'commander'
export const inject = ['tools']

export function apply(ctx, config = {}) {
  const python = config.python || 'python3'
  // 默认把“本插件所在仓库”当作 workspace：本地目录安装时无需填写绝对路径。
  const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
  const defaultWorkspace = existsSync(path.join(repoRoot, 'commander', '__init__.py'))
    ? repoRoot
    : process.cwd()
  const workspace = path.resolve(config.workspace || defaultWorkspace)
  const state = path.resolve(config.state || path.join(workspace, 'state', 'commander'))
  const timeout = Number(config.timeoutMs || 120000)
  const defaultProfile = config.profile || 'project'

  async function runCli(cliArgs) {
    try {
      const { stdout, stderr } = await execFileAsync(
        python,
        ['-m', 'commander', ...cliArgs],
        {
          cwd: workspace,
          timeout,
          maxBuffer: 8 * 1024 * 1024,
          env: { ...process.env, PYTHONPATH: workspace },
        },
      )
      const text = String(stdout || '').trim()
      if (!text) throw new Error(String(stderr || '').trim() || 'commander 没有输出')
      return JSON.parse(text)
    } catch (error) {
      const detail = [error?.stderr, error?.stdout].filter(Boolean).join('\n').trim()
      throw new Error(`commander 执行失败：${detail || error?.message || error}`)
    }
  }

  function baseArgs(profile) {
    return ['--state', state, '--workspace', workspace,
            '--profile', profile || defaultProfile]
  }

  const tools = [
    {
      name: 'commander_tick',
      description: '让指挥官对一个问题做一次完整判断：采集信号、多视角、正反合、方向卡、停手线。适合“该不该/先做哪个/怎么取舍”类问题。',
      parameters: {
        type: 'object',
        additionalProperties: false,
        required: ['question'],
        properties: {
          question: { type: 'string', description: '要判断的问题' },
          profile: {
            type: 'string',
            enum: ['project', 'market', 'media', 'data', 'software', 'hardware'],
            description: '领域包；省略时用插件配置',
          },
          signals: {
            type: 'array',
            items: { type: 'object' },
            description: '追加信号：title/content/source/reliability/tags/direction/payload',
          },
          as_of: { type: 'string', description: '判断时点 ISO；省略用当前时间' },
          scan: { type: 'boolean', description: '扫描 docs/ 最近文档作为现场证据，默认 false' },
          knowledge: { type: 'boolean', description: '读取 knowledge/*.yaml 行业底座，默认 true' },
          push: { type: 'boolean', description: '是否同时生成主动推送，默认 false' },
        },
      },
      output: OUTPUT,
      async execute(args) {
        const cli = ['tick', '--json', ...baseArgs(args.profile),
                     '--question', String(args.question || '')]
        if (args.as_of) cli.push('--as-of', String(args.as_of))
        if (args.scan === true) cli.push('--scan')
        if (args.knowledge !== false) cli.push('--knowledge')
        for (const signal of args.signals || []) cli.push('--signal', JSON.stringify(signal))
        if (args.push !== true) cli.push('--no-push')
        const result = await runCli(cli)
        return {
          text: renderCard(result),
          decision_id: result.direction?.id,
          verdict: result.direction?.verdict,
          human_gate: Boolean(result.direction?.human_gate),
        }
      },
    },
    {
      name: 'commander_brief',
      description: '生成指挥官的每日/每周简报：最新方向、待复核信念、复盘校准。适合开场或收尾时快速对齐。',
      parameters: {
        type: 'object',
        additionalProperties: false,
        properties: {
          profile: {
            type: 'string',
            enum: ['project', 'market', 'media', 'data', 'software', 'hardware'],
          },
        },
      },
      output: OUTPUT,
      async execute(args) {
        const payload = await runCli(['brief', '--json', ...baseArgs(args.profile)])
        return { text: payload.brief || JSON.stringify(payload, null, 2) }
      },
    },
    {
      name: 'commander_status',
      description: '查看指挥官的信号/信念/方向/推送/复盘账本与校准情况。',
      parameters: {
        type: 'object',
        additionalProperties: false,
        properties: {
          profile: {
            type: 'string',
            enum: ['project', 'market', 'media', 'data', 'software', 'hardware'],
          },
        },
      },
      output: OUTPUT,
      async execute(args) {
        const status = await runCli(['status', '--json', ...baseArgs(args.profile)])
        return { text: renderStatus(status) }
      },
    },
    {
      name: 'commander_outcome',
      description: '复盘一个方向卡的实际结果，并让指挥官修订相关信念的置信度。用于“上次那个判断后来怎么样了”。',
      parameters: {
        type: 'object',
        additionalProperties: false,
        required: ['decision_id', 'result'],
        properties: {
          decision_id: { type: 'string', description: '方向卡 id（commander_tick 返回）' },
          result: { type: 'string', enum: ['success', 'failure', 'partial_success'] },
          metrics: { type: 'object', description: '实际指标，如 {"cac": 350}' },
          lesson: { type: 'string', description: '一句话教训' },
          profile: {
            type: 'string',
            enum: ['project', 'market', 'media', 'data', 'software', 'hardware'],
          },
        },
      },
      output: OUTPUT,
      async execute(args) {
        const cli = ['outcome', '--json', ...baseArgs(args.profile),
                     '--decision-id', String(args.decision_id),
                     '--result', String(args.result)]
        for (const [key, value] of Object.entries(args.metrics || {})) {
          cli.push('--metric', `${key}=${value}`)
        }
        if (args.lesson) cli.push('--lesson', String(args.lesson))
        const result = await runCli(cli)
        const revised = (result.beliefs_revised || [])
          .map(item => `- ${item.claim}：${item.from} → ${item.to}`)
          .join('\n')
        return {
          text: [
            `✅ 复盘已记录：${result.decision_id} → ${result.result}`,
            revised || '本次没有绑定可修订信念',
            result.lesson ? `教训：${result.lesson}` : '',
          ].filter(Boolean).join('\n'),
          decision_id: result.decision_id,
        }
      },
    },
    {
      name: 'commander_profiles',
      description: '列出指挥官支持的领域包（项目/市场/内容/数据/软件/硬件）及各自的北极星。',
      parameters: { type: 'object', additionalProperties: false, properties: {} },
      output: OUTPUT,
      async execute() {
        const items = await runCli(['profiles', '--json'])
        const text = items.map(item => `${item.id}｜${item.title}｜${item.north_star}`).join('\n')
        return { text }
      },
    },
  ]

  for (const definition of tools) {
    ctx.effect(() => ctx.tools.register(definition), `commander.${definition.name}`)
  }
}
