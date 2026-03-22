import os
import sqlite3
import anthropic
from flask import Flask, render_template, request, jsonify, redirect, url_for

app = Flask(__name__)
app.secret_key = os.environ.get('APP_SECRET_KEY', 'dev-secret-key')

PADDLE_API_KEY = os.environ.get('PADDLE_API_KEY', '')
PADDLE_PRICE_ID = os.environ.get('PADDLE_PRICE_ID', '')
PADDLE_SANDBOX = os.environ.get('PADDLE_SANDBOX', 'true').lower() == 'true'
PLAUSIBLE_DOMAIN = os.environ.get('PLAUSIBLE_DOMAIN', '')
ANTHROPIC_API_KEY = os.environ.get('ANTHROPIC_API_KEY', '')

DB_PATH = os.path.join(os.path.dirname(__file__), 'data.db')


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL,
                review TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()


init_db()


@app.route('/')
def index():
    return render_template(
        'index.html',
        paddle_price_id=PADDLE_PRICE_ID,
        paddle_sandbox=PADDLE_SANDBOX,
        plausible_domain=PLAUSIBLE_DOMAIN,
    )


@app.route('/review', methods=['POST'])
def review():
    data = request.get_json()
    if not data or not data.get('content'):
        return jsonify({'error': 'No content provided'}), 400

    content = data['content'].strip()
    if not content:
        return jsonify({'error': 'Content is empty'}), 400

    if len(content) > 5000:
        return jsonify({'error': 'Content too long (max 5000 characters)'}), 400

    try:
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        message = client.messages.create(
            model='claude-sonnet-4-6',
            max_tokens=1024,
            messages=[
                {
                    'role': 'user',
                    'content': (
                        'You are a professional content editor. Review the following content and provide:\n'
                        '1. A brief overall assessment (1-2 sentences)\n'
                        '2. Key strengths (bullet points)\n'
                        '3. Areas for improvement (bullet points)\n'
                        '4. A specific rewrite suggestion for the weakest part\n\n'
                        'Be concise, actionable, and constructive.\n\n'
                        f'Content to review:\n{content}'
                    ),
                }
            ],
        )
    except Exception as e:
        return jsonify({'error': 'AI service unavailable. Please try again later.'}), 503

    review_text = message.content[0].text

    with get_db() as conn:
        conn.execute(
            'INSERT INTO reviews (content, review) VALUES (?, ?)',
            (content, review_text),
        )
        conn.commit()

    return jsonify({'review': review_text})


@app.route('/health')
def health():
    return jsonify({'status': 'ok'})


@app.route('/success')
def success():
    return render_template('success.html', plausible_domain=PLAUSIBLE_DOMAIN)


@app.route('/cancel')
def cancel():
    return render_template('cancel.html', plausible_domain=PLAUSIBLE_DOMAIN)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
