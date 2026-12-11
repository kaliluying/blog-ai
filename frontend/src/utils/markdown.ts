/**
 * Markdown 工具模块
 *
 * 提供 Markdown 到 HTML 的转换、代码语法高亮与 XSS 防护：
 * - 支持标题、段落、引用、无序/有序列表、任务列表、GFM 表格、分隔线、图片、链接、行内格式
 * - 使用 highlight.js 按需注册常用语言高亮代码块
 * - 使用 DOMPurify 白名单消毒输出
 */

import DOMPurify from 'dompurify'
import hljs from 'highlight.js/lib/core'
import javascript from 'highlight.js/lib/languages/javascript'
import typescript from 'highlight.js/lib/languages/typescript'
import python from 'highlight.js/lib/languages/python'
import bash from 'highlight.js/lib/languages/bash'
import json from 'highlight.js/lib/languages/json'
import css from 'highlight.js/lib/languages/css'
import xml from 'highlight.js/lib/languages/xml'
import sql from 'highlight.js/lib/languages/sql'
import yaml from 'highlight.js/lib/languages/yaml'
import markdownLang from 'highlight.js/lib/languages/markdown'

hljs.registerLanguage('javascript', javascript)
hljs.registerLanguage('js', javascript)
hljs.registerLanguage('typescript', typescript)
hljs.registerLanguage('ts', typescript)
hljs.registerLanguage('python', python)
hljs.registerLanguage('py', python)
hljs.registerLanguage('bash', bash)
hljs.registerLanguage('sh', bash)
hljs.registerLanguage('shell', bash)
hljs.registerLanguage('json', json)
hljs.registerLanguage('css', css)
hljs.registerLanguage('html', xml)
hljs.registerLanguage('xml', xml)
hljs.registerLanguage('vue', xml)
hljs.registerLanguage('sql', sql)
hljs.registerLanguage('yaml', yaml)
hljs.registerLanguage('yml', yaml)
hljs.registerLanguage('markdown', markdownLang)
hljs.registerLanguage('md', markdownLang)

const ALLOWED_PROTOCOLS = ['http:', 'https:']
const SAFE_DATA_IMAGE_RE = /^data:image\/(png|jpe?g|gif|webp);base64,[A-Za-z0-9+/=]+$/i

const escapeHtml = (str: string): string =>
  str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')

const sanitizeUrl = (url: string, allowDataImage: boolean = false): string | null => {
  const trimmed = url.trim()
  if (!trimmed) return null

  if (allowDataImage && SAFE_DATA_IMAGE_RE.test(trimmed)) {
    return trimmed
  }

  if (/^\s*(javascript|data|vbscript|file|ftp):/i.test(trimmed)) {
    return null
  }

  const isSafeProtocol =
    ALLOWED_PROTOCOLS.some((p) => trimmed.toLowerCase().startsWith(p)) ||
    trimmed.startsWith('/') ||
    !trimmed.includes(':')

  return isSafeProtocol ? encodeURI(trimmed) : null
}

const processLink = (_: string, text: string, url: string): string => {
  const safeUrl = sanitizeUrl(url, false) || '#'
  return `<a href="${safeUrl}" target="_blank" rel="noopener noreferrer">${text}</a>`
}

const processImage = (_: string, alt: string, url: string): string => {
  const safeUrl = sanitizeUrl(url, true)
  if (!safeUrl) {
    return escapeHtml(alt || '')
  }
  // 不少图床按 Referer 防盗链，带上本站地址就 403，只能不带 Referer
  return `<img src="${safeUrl}" alt="${escapeHtml(alt)}" loading="lazy" referrerpolicy="no-referrer">`
}

const parseInlineMarkdown = (raw: string): string => {
  const inlineCodes: string[] = []

  let text = raw.replace(/`([^`]+)`/g, (_match, code: string) => {
    const idx = inlineCodes.length
    inlineCodes.push(`<code>${escapeHtml(code)}</code>`)
    return `\u0000INLINECODE_${idx}\u0000`
  })

  const mediaTokens: string[] = []
  text = text.replace(/!\[([^\]]*)\]\(([^)]+)\)/g, (_m, alt: string, url: string) => {
    const idx = mediaTokens.length
    mediaTokens.push(processImage(_m, alt, url))
    return `\u0000MEDIA_${idx}\u0000`
  })
  text = text.replace(/\[([^\]]+)\]\(([^)]+)\)/g, (_m, label: string, url: string) => {
    const idx = mediaTokens.length
    mediaTokens.push(processLink(_m, escapeHtml(label), url))
    return `\u0000MEDIA_${idx}\u0000`
  })

  text = escapeHtml(text)
  text = text.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
  text = text.replace(/\*([^*]+)\*/g, '<em>$1</em>')
  text = text.replace(/~~([^~]+)~~/g, '<del>$1</del>')

  text = text.replace(/\u0000MEDIA_(\d+)\u0000/g, (_m, i: string) => mediaTokens[Number(i)] || '')
  text = text.replace(/\u0000INLINECODE_(\d+)\u0000/g, (_m, i: string) => inlineCodes[Number(i)] || '')

  return text
}

const highlightCode = (lang: string, code: string): string => {
  const normalizedLang = lang.trim().toLowerCase()
  if (normalizedLang && hljs.getLanguage(normalizedLang)) {
    try {
      return hljs.highlight(code, { language: normalizedLang }).value
    } catch {
      return escapeHtml(code)
    }
  }
  return escapeHtml(code)
}

const defaultCodeBlockHandler = (_match: string, lang: string, code: string): string => {
  const cls = lang ? ` class="hljs language-${escapeHtml(lang)}"` : ' class="hljs"'
  return `<pre><code${cls}>${highlightCode(lang, code)}</code></pre>`
}

const codeBlockWithEncoding = (_match: string, lang: string, code: string): string => {
  const encodedCode = btoa(unescape(encodeURIComponent(code)))
  const langClass = lang ? ` class="code-block language-${escapeHtml(lang)}"` : ' class="code-block"'
  const codeClass = lang ? ` class="hljs language-${escapeHtml(lang)}"` : ' class="hljs"'
  return `<pre${langClass} data-code="${encodedCode}"><code${codeClass}>${highlightCode(lang, code)}</code></pre>`
}

const splitTableRow = (line: string): string[] => {
  const trimmed = line.trim().replace(/^\|/, '').replace(/\|$/, '')
  return trimmed.split('|').map((cell) => cell.trim())
}

const isTableSeparator = (line: string): boolean => {
  const trimmed = line.trim()
  if (!trimmed.includes('|')) return false
  const cells = splitTableRow(trimmed)
  return cells.length > 0 && cells.every((cell) => /^:?-{3,}:?$/.test(cell))
}

const convertMarkdown = (
  text: string,
  codeBlockHandler: (match: string, lang: string, code: string) => string = defaultCodeBlockHandler
): string => {
  const normalized = text.replace(/\r\n?/g, '\n')
  const codeBlocks: string[] = []

  const withPlaceholders = normalized.replace(
    /```([\w-]*)\n([\s\S]*?)```/g,
    (match, lang: string, code: string) => {
      const idx = codeBlocks.length
      codeBlocks.push(codeBlockHandler(match, lang, code))
      return `\n\n\u0000CODEBLOCK_${idx}\u0000\n\n`
    }
  )

  const lines = withPlaceholders.split('\n')
  const htmlParts: string[] = []
  let listType: 'ul' | 'ol' | null = null
  let paragraphLines: string[] = []

  const flushParagraph = () => {
    if (paragraphLines.length > 0) {
      htmlParts.push(`<p>${paragraphLines.map(parseInlineMarkdown).join('<br>')}</p>`)
      paragraphLines = []
    }
  }

  const flushList = () => {
    if (listType) {
      htmlParts.push(`</${listType}>`)
      listType = null
    }
  }

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]!
    const trimmed = line.trim()

    if (!trimmed) {
      flushParagraph()
      flushList()
      continue
    }

    const codeMatch = trimmed.match(/^\u0000CODEBLOCK_(\d+)\u0000$/)
    if (codeMatch) {
      flushParagraph()
      flushList()
      htmlParts.push(codeBlocks[Number(codeMatch[1])] || '')
      continue
    }

    // GFM 表格检测（表头行 + 分隔行）
    if (trimmed.includes('|') && i + 1 < lines.length && isTableSeparator(lines[i + 1]!)) {
      flushParagraph()
      flushList()
      const headers = splitTableRow(trimmed)
      i += 1 // 跳过分隔行
      const rows: string[][] = []
      while (i + 1 < lines.length && lines[i + 1]!.trim().includes('|')) {
        i += 1
        rows.push(splitTableRow(lines[i]!))
      }
      const thead = `<thead><tr>${headers.map((h) => `<th>${parseInlineMarkdown(h)}</th>`).join('')}</tr></thead>`
      const tbody =
        rows.length > 0
          ? `<tbody>${rows
              .map(
                (row) =>
                  `<tr>${headers
                    .map((_, colIdx) => `<td>${parseInlineMarkdown(row[colIdx] || '')}</td>`)
                    .join('')}</tr>`
              )
              .join('')}</tbody>`
          : ''
      htmlParts.push(`<div class="table-wrapper"><table>${thead}${tbody}</table></div>`)
      continue
    }

    if (/^(?:---+|\*\*\*+)$/.test(trimmed)) {
      flushParagraph()
      flushList()
      htmlParts.push('<hr>')
      continue
    }

    const headingMatch = line.match(/^(#{1,6})\s+(.+)$/)
    if (headingMatch) {
      flushParagraph()
      flushList()
      const level = headingMatch[1]!.length
      htmlParts.push(`<h${level}>${parseInlineMarkdown(headingMatch[2]!)}</h${level}>`)
      continue
    }

    const quoteMatch = line.match(/^>\s?(.*)$/)
    if (quoteMatch) {
      flushParagraph()
      flushList()
      htmlParts.push(`<blockquote>${parseInlineMarkdown(quoteMatch[1]!)}</blockquote>`)
      continue
    }

    // 任务列表 (- [ ] / - [x])
    const taskMatch = line.match(/^[-*]\s+\[([ xX])\]\s+(.+)$/)
    if (taskMatch) {
      flushParagraph()
      if (listType !== 'ul') {
        flushList()
        listType = 'ul'
        htmlParts.push('<ul class="task-list">')
      }
      const checked = taskMatch[1]!.toLowerCase() === 'x'
      const box = `<span class="task-checkbox${checked ? ' is-checked' : ''}" aria-hidden="true">${checked ? '✓' : ''}</span>`
      htmlParts.push(`<li class="task-item">${box}<span>${parseInlineMarkdown(taskMatch[2]!)}</span></li>`)
      continue
    }

    const ulMatch = line.match(/^[-*]\s+(.+)$/)
    if (ulMatch) {
      flushParagraph()
      if (listType !== 'ul') {
        flushList()
        listType = 'ul'
        htmlParts.push('<ul>')
      }
      htmlParts.push(`<li>${parseInlineMarkdown(ulMatch[1]!)}</li>`)
      continue
    }

    const olMatch = line.match(/^\d+\.\s+(.+)$/)
    if (olMatch) {
      flushParagraph()
      if (listType !== 'ol') {
        flushList()
        listType = 'ol'
        htmlParts.push('<ol>')
      }
      htmlParts.push(`<li>${parseInlineMarkdown(olMatch[1]!)}</li>`)
      continue
    }

    flushList()
    paragraphLines.push(line)
  }

  flushParagraph()
  flushList()

  return htmlParts.join('')
}

export const renderMarkdown = (text: string): string => {
  if (!text) return ''
  return convertMarkdown(text, defaultCodeBlockHandler)
}

export const renderMarkdownWithCode = (text: string): string => {
  if (!text) return ''
  return convertMarkdown(text, codeBlockWithEncoding)
}

const ALLOWED_TAGS = [
  'p', 'br', 'strong', 'em', 'del', 'code', 'pre', 'span', 'div',
  'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
  'ul', 'ol', 'li', 'blockquote', 'hr',
  'table', 'thead', 'tbody', 'tr', 'th', 'td',
  'a', 'img',
]

const SAFE_ALLOWED_ATTR = ['href', 'target', 'class', 'rel', 'src', 'alt', 'title', 'loading', 'aria-hidden', 'referrerpolicy']
const CODE_ALLOWED_ATTR = [...SAFE_ALLOWED_ATTR, 'data-code', 'data-src']

export const renderMarkdownSafe = (text: string): string => {
  const html = renderMarkdown(text)
  return DOMPurify.sanitize(html, {
    ALLOWED_TAGS,
    ALLOWED_ATTR: SAFE_ALLOWED_ATTR,
  })
}

export const renderMarkdownWithCodeSafe = (text: string): string => {
  const html = renderMarkdownWithCode(text)
  return DOMPurify.sanitize(html, {
    ALLOWED_TAGS,
    ALLOWED_ATTR: CODE_ALLOWED_ATTR,
  })
}

export const decodeCode = (encodedCode: string): string => {
  try {
    return decodeURIComponent(escape(atob(encodedCode)))
  } catch {
    return ''
  }
}
