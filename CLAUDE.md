# CLAUDE.md

## Code Style

**Python Conventions**:
- Type hints required for function signatures: `def train(config: dict[str, Any]) -> LSTMModel`
- Async/await for asynchronous database operations: `await Ticker.findByTicker(ticker)`
- Modern list/dict syntax: `list[str]` not `List[str]`, `dict[str, Any]` not `Dict[str, Any]`
- Logging via `app.core.utils.logger.get_logger(__name__)`

**General Conventions**:
- Double-quotes take priority
- Type definitions syntax: `obj:Type` not `obj: Type`
- Response bodies generally follow this convention -> {"result":"Ok", "subject":{}}