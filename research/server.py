"""Standalone research web server, independent of legacy RAG, DB and auth."""
from flask import Flask,redirect,jsonify
from research.web import bp

def create_app():
    app=Flask(__name__);app.config["MAX_CONTENT_LENGTH"]=25*1024*1024
    app.register_blueprint(bp)
    @app.get("/")
    def index():return redirect("/research")
    @app.errorhandler(413)
    def too_large(_):return jsonify(error="Upload exceeds 25 MB."),413
    return app

app=create_app()
if __name__=="__main__":
    import os
    app.run(host="127.0.0.1",port=int(os.environ.get("PORT","5050")))
