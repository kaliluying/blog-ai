import { describe, it, expect } from 'vitest'
import {
  renderMarkdownSafe,
  renderMarkdownWithCodeSafe,
  decodeCode,
} from '@/utils/markdown'

describe('markdown utils', () => {
  it('renders headings, lists, and inline formatting cleanly', () => {
    const md = `# 标题\n\n- 第一项\n- 第二项\n\n1. 有序一\n2. 有序二\n\n这是**粗体**和*斜体*`
    const html = renderMarkdownSafe(md)
    expect(html).toContain('<h1>标题</h1>')
    expect(html).toContain('<ul><li>第一项</li><li>第二项</li></ul>')
    expect(html).toContain('<ol><li>有序一</li><li>有序二</li></ol>')
    expect(html).toContain('<strong>粗体</strong>')
    expect(html).toContain('<em>斜体</em>')
  })

  it('does not parse markdown syntax inside fenced code blocks or inline code', () => {
    const md = "```python\n# not heading\nx = '**not bold**'\n```\n\n行内 `**keep**` 文本"
    const html = renderMarkdownWithCodeSafe(md)
    expect(html).toContain('<pre class="code-block language-python" data-code="')
    expect(html).not.toContain('<h1>not heading</h1>')
    expect(html).not.toContain('<strong>not bold</strong>')
    expect(html).toContain('<code>**keep**</code>')

    const match = html.match(/data-code="([^"]+)"/)
    expect(match).not.toBeNull()
    expect(decodeCode(match![1]!)).toBe("# not heading\nx = '**not bold**'\n")
  })

  it('renders markdown images and strips dangerous URLs/XSS', () => {
    const md = [
      '![示例图片](https://example.com/pic.png)',
      '![恶意图片](javascript:alert(1))',
      '[安全链接](https://example.com)',
      '[恶意链接](javascript:alert(1))',
      '<script>alert("xss")</script>',
    ].join('\n\n')

    const html = renderMarkdownWithCodeSafe(md)
    expect(html).toContain('<img')
    expect(html).toContain('src="https://example.com/pic.png"')
    expect(html).toContain('alt="示例图片"')
    expect(html).toContain('href="https://example.com"')
    expect(html).not.toContain('javascript:')
    expect(html).not.toContain('<script>')
  })

  it('highlights fenced code blocks and renders GFM tables and task lists', () => {
    const md = [
      '```python',
      'def greet(name):',
      '    return name',
      '```',
      '',
      '| 名称 | 状态 |',
      '| --- | --- |',
      '| 博客 | 完成 |',
      '',
      '- [x] 已完成任务',
      '- [ ] 待办任务',
    ].join('\n')

    const html = renderMarkdownWithCodeSafe(md)
    expect(html).toContain('hljs-keyword')
    expect(html).toContain('<table><thead><tr><th>名称</th><th>状态</th></tr></thead>')
    expect(html).toContain('<td>博客</td><td>完成</td>')
    expect(html).toContain('task-checkbox is-checked')
    expect(html).toContain('已完成任务')
    expect(html).toContain('待办任务')
  })
})
