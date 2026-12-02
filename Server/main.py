from fastapi import FastAPI

app = FastAPI(title="Log Collector Server")

@app.get("/health")
def health():
	return {"status": "ok"}
