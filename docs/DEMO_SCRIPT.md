# Demo script (five minutes)

1. **Open the landing page (0:00).** Point out the product name, tagline ("From source code to living
   documentation") and the feature cards.
2. **Try the sample (0:20).** Select **Try a sample project**. Show the job progress and completed
   status. Point out the extracted counts: 24 symbols, 4 API routes, dependencies and health.
3. **Documentation workspace (1:00).** Open **Documentation**. Show the page list, rendered overview,
   source references and generated summary. Search for `tasks.py` and open the module page. Point out
   source-authored docstrings versus generated summaries.
4. **Manual edit and incremental regeneration (1:45).** Edit a page and save it; show the
   **Edited manually** badge. Describe a source change and select **Regenerate** with overwrite off.
   Show the change summary and that the manual edit was kept.
5. **Architecture (2:30).** Open **Architecture**. Show module dependencies and the API route map.
   Toggle Mermaid source and export `.mmd`.
6. **Health centre (3:00).** Open **Health**. Show the score, metric table with weights and effective
   weights, recommendations with source locations, and the methodology note.
7. **Exports (3:30).** Download the Markdown ZIP and MkDocs configuration. Mention the built site ZIP
   and health report exports.
8. **Security (4:00).** Open **Import**, enter an invalid URL to show validation. Switch to ZIP upload
   and explain traversal, symlink and size checks (and the demo restriction on the public instance).
9. **Isolation (4:20).** Open a private window and show that the project URL returns "Project not found".
10. **CLI (4:40).** Run `autodoc check examples/sample-python --min-score 70` and show the exit code
    and metric output. Close with the documentation website link.
