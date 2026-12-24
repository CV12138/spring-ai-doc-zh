# Spring AI 中文参考文档

基于 [Spring AI 官方参考文档](https://docs.spring.io/spring-ai/reference) 翻译的中文版，完整保留官方的 **Antora 目录结构、导航层级、页面样式与构建配置**，便于对照阅读与持续同步上游更新。

## 目录结构

```text
spring-ai-docs/src/main/antora/
├── antora-playbook.yml          # 与官方一致的构建配置（UI 主题沿用官方 antora-ui-spring）
├── antora.yml                   # 组件、版本与属性定义（与官方一致）
└── modules/ROOT/
    ├── nav.adoc                 # 中文导航（xref 路径与官方完全一致）
    ├── pages/                   # 208 个中文页面，路径与官方一一对应
    ├── partials/                # 8 个可复用片段
    └── images/                  # 官方插图（SVG 随仓库提供）
```

## 本地构建

需要 Node.js 与 Antora：

```bash
npm i -g @antora/cli@3.2.0-alpha.6 @antora/site-generator@3.2.0-alpha.6
cd spring-ai-docs/src/main/antora
antora --fetch antora-playbook.yml
```

构建产物默认输出至 `build/site`，样式使用官方 `antora-ui-spring` UI Bundle。

## 翻译约定

- 章节路径、文件名、xref 链接、`include::`、属性、代码块与行内代码均保持与官方一致，不做改动。
- 只翻译正文、标题、列表项、表格单元格、链接显示文本与图片说明。
- 专有名词与技术标识符（如 `Spring AI`、`ChatClient`、`Advisor`、`MCP`、`RAG`、`Token`）保留英文；概念性术语统一为中文（如"向量存储""聊天模型""工具调用""结构化输出""会话记忆"）。
- 翻译基于官方仓库 `spring-projects/spring-ai` 当前主干的 `spring-ai-docs` 目录。

## 上游同步

上游文档更新后，可按官方 `nav.adoc` 的 xref 路径逐页对照补齐或更新译文，保持本仓库目录与官方一致。

## 许可

文档翻译遵循原项目的 [Apache-2.0](https://github.com/spring-projects/spring-ai/blob/main/LICENSE) 许可；仓库 LICENSE 沿用创建时的 MIT 许可。
