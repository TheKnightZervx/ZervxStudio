# Architecture

All code lives in the `zervx_ai_editor` package. Engines depend on `core` and
`utils`, never on `interface`, so each can be tested without a window.

Long work runs in background jobs that report progress and can be cancelled.
The source video is never modified.
