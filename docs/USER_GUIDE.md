# User guide

## Landing page

The landing page shows the product identity and tagline, an overview of implemented features, and entry
points: analyze a repository, try a sample project, open the dashboard, open the GitHub repository and
open this documentation website.

## Dashboard

The dashboard lists projects for **the current browser session only**. Each row shows the project name,
source type, status, languages, symbol count and documentation health. Running jobs show progress.
Actions: import a repository, upload an archive, start a sample project, open or delete a project.

Projects are isolated by a signed session cookie. A different browser or session cannot read, export,
edit or delete your projects.

## Repository import

Three import methods are available:

- **Public GitHub URL.** Only `https://github.com/owner/repo` is accepted. An optional branch or commit
  can be given. Imports are shallow. Git hooks, submodules, build scripts and package installation are
  never run.
- **ZIP archive.** Available in local mode. In public demo mode ZIP upload is disabled to protect shared
  resources. Archives are checked for path traversal, absolute paths, symlinks, encryption, file count and
  size limits.
- **Sample projects.** Bundled and labelled Python, JavaScript and Java sample projects.

Import settings:

| Setting | Meaning |
| --- | --- |
| Documentation site theme | Light (with dark toggle) or dark default for the generated MkDocs site. |
| Branding accent colour | Material theme primary/accent colour of the generated site. |
| Diagram node limit | Maximum nodes before diagrams are grouped (5-60). |
| Excluded paths | Comma or newline separated files/folders to skip. |
| Build the MkDocs website | Build the site right after generation. |
| Overwrite pages edited by hand | Also kept as a checkbox on the project page and in documentation. |
| AI assistance | Optional and disabled by default. Needs server enablement and explicit consent. |

## Project overview

Shows repository information, source revision, file and symbol counts, languages, dependency table,
API routes, analysis warnings, build status, recent change summary, documentation health and export
links. While a job runs, a progress bar shows the current step. Regeneration can preserve or overwrite
manual edits.

## Documentation workspace

- Left side: page list with search. Pages marked as **edited** were changed by hand.
- Right side: rendered Markdown preview with **Generated** or **Edited manually** badge and source references.
- **Edit** switches to a plain Markdown editor. **Save** marks the page as manually edited.
- **Regenerate** re-analyzes the source. Only affected pages change. Manual edits are kept unless
  **Overwrite manual edits** is checked.
- Raw HTML in Markdown is shown as text. Mermaid code blocks are rendered with the strict security level.
- Exports: Markdown ZIP, full ZIP, MkDocs configuration, built website ZIP, diagrams ZIP.

## Architecture explorer

Choose a diagram: high-level architecture, module dependencies, package relationships, class
inheritance, or API route map. **Show Mermaid source** shows the diagram text. **Export .mmd** downloads
the Mermaid source. Solid arrows show relationships found in source. Dashed arrows or `external` labels
show inferred or out-of-scope elements. Runtime communication is not shown.

## Documentation health centre

Shows the overall score, grade, applicable weight coverage, per-metric table with base weight, effective
weight, status and score, recommendations with source locations, missing documentation, broken internal
links, stale pages, the method and the disclaimer. Export JSON or Markdown.

See [Scoring methodology](SCORING_METHODOLOGY.md) for the rules.

## Settings and help

- Application theme (dark or light), stored in this browser.
- Generation defaults for new imports, stored in this browser.
- Optional AI configuration and how to enable it on the server.
- Supported languages and their support level.
- Security and privacy information, and known limitations.
- About this deployment: version, mode (local or public demo), limits and AI status.
