# Bibliotecas necessarias serao Importadas Abaixo
# Necessario instalação
from flask import Flask, render_template, request, session, redirect, url_for, flash, jsonify
import requests
import pymysql
import mercadopago
import json
from datetime import datetime
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Inicio APP
app = Flask(__name__)
app.secret_key = 'gabriel'

# Bling API Tokens
TOKEN = "a087e0cc847872a1df6832c8e6b68f1469bc1103"
BASE_API_URL = "https://api.bling.com.br/Api/v3/produtos"

# Email config
EMAIL_REMETENTE = "castanhogabriel639@gmail.com"
SENHA_EMAIL = "hvch nwoc klwn qsyv"


# Mercado Pago SDK com TOKEN de TESTE
sdk = mercadopago.SDK("APP_USR-6020544812998995-051312-d1d6d3580d0d57524411a722c6287ddf-2435196279")
def enviar_email(destinatario, assunto, mensagem_html):
    try:
        msg = MIMEMultipart()
        msg['From'] = EMAIL_REMETENTE
        msg['To'] = destinatario
        msg['Subject'] = assunto

        msg.attach(MIMEText(mensagem_html, 'html'))

        with smtplib.SMTP('smtp.gmail.com', 587) as servidor:
            servidor.starttls()
            servidor.login(EMAIL_REMETENTE, SENHA_EMAIL)
            servidor.send_message(msg)
    except Exception as e:
        print(f"Erro ao enviar e-mail: {str(e)}")


def conectar_db():
    return pymysql.connect(
        host='localhost',
        user='root',
        password='root',
        database='flask_loja',
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor
    )


@app.route('/')
def home_redirect():
    return render_template('index.html')


@app.route('/ajuda')
def ajuda():
    return render_template('ajuda.html')


@app.route('/adicionar_carrinho', methods=['POST'])
def adicionar_carrinho():
    produto_id = request.form.get('produto_id')
    nome = request.form.get('nome')

    # ✅ Corrige o formato do preço (de "12,34" para 12.34)
    preco_raw = request.form.get('preco', '0')
    preco_str = str(preco_raw).replace(',', '.')
    try:
        preco = float(preco_str)
    except ValueError:
        flash('❌ Preço inválido para o produto.')
        return redirect(url_for('listar_produtos'))

    imagem_url = request.form.get('imagem_url', '')
    descricao = request.form.get('descricao', '')

    if 'carrinho' not in session:
        session['carrinho'] = []

    session['carrinho'].append({
        'id': produto_id,
        'nome': nome,
        'preco': preco,
        'imagem_url': imagem_url,
        'descricao': descricao,
        'quantidade': 1
    })

    session.modified = True
    flash(f'✅ "{nome}" foi adicionado ao carrinho.')
    return redirect(url_for('listar_produtos'))

@app.route('/remover_item/<produto_id>')
def remover_item(produto_id):
    if 'carrinho' in session:
        for i, item in enumerate(session['carrinho']):
            if item['id'] == produto_id:
                del session['carrinho'][i]
                break
        session.modified = True
    return redirect(url_for('carrinho'))


@app.route('/atualizar_frete', methods=['POST'])
def atualizar_frete():
    data = request.get_json()
    session['frete'] = {
        'valor': data['valor'],
        'prazo': data['prazo'],
        'cidade': data['cidade'],
        'uf': data['uf']
    }
    return jsonify({'ok': True})

@app.route('/carrinho')
def carrinho():
    carrinho = session.get('carrinho', [])

    # Subtotal é a soma de todos os itens * quantidade
    subtotal = sum(item['preco'] * item.get('quantidade', 1) for item in carrinho)

    # Recupera valor do frete da sessão (se existir)
    frete_info = session.get('frete')
    frete_valor = frete_info['valor'] if frete_info else 0.0

    # Total com frete
    total = subtotal + frete_valor

    return render_template(
        'carrinho.html',
        carrinho=carrinho,
        subtotal=subtotal,
        total=total,
        frete=frete_info  # opcional, se quiser exibir cidade/UF
    )


@app.route('/admin/excluir_pedido/<int:pedido_id>', methods=['POST'])
def excluir_pedido(pedido_id):
    try:
        conn = conectar_db()
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM itens_pedido WHERE pedido_id = %s", (pedido_id,))
            cursor.execute("DELETE FROM pedidos WHERE id = %s", (pedido_id,))
            conn.commit()
        conn.close()
        flash("Pedido excluído com sucesso.")
    except Exception as e:
        flash(f"Erro ao excluir pedido: {str(e)}")
    return redirect(url_for('admin_pedidos'))

@app.route('/admin/marcar_entregue/<int:pedido_id>', methods=['POST'])
def marcar_entregue(pedido_id):
    try:
        conn = conectar_db()
        with conn.cursor() as cursor:
            # Alterna o status entre entregue (1) e pendente (0)
            cursor.execute("UPDATE pedidos SET entregue = NOT COALESCE(entregue, 0) WHERE id = %s", (pedido_id,))
            conn.commit()
        conn.close()
        flash("Status do pedido atualizado.")
    except Exception as e:
        flash(f"Erro ao atualizar status: {str(e)}")
    return redirect(url_for('admin_pedidos'))

@app.route('/limpar_carrinho')
def limpar_carrinho():
    session.pop('carrinho', None)
    return redirect(url_for('carrinho'))


@app.route('/produtos')
def listar_produtos():
    pagina = request.args.get('pagina', default=1, type=int)
    id_categoria = request.args.get('idCategoria')
    params = {'pagina': pagina}
    if id_categoria:
        params['idCategoria'] = id_categoria

    headers = {
        'Accept': 'application/json',
        'Authorization': f'Bearer {TOKEN}'
    }

    try:
        response = requests.get(BASE_API_URL, headers=headers, params=params)
        response.raise_for_status()
        data = response.json()
        produtos = data.get("data", [])
        for produto in produtos:
            produto['descricaoCurta'] = produto.get("descricaoCurta", "Descrição não disponível")


        return render_template("produtos.html", produtos=produtos)
    except requests.exceptions.RequestException as e:
        return f"Erro ao acessar a API: {str(e)}<br>Resposta da API: {response.text if response else 'Sem resposta'}"


@app.route('/checkout')
def checkout():
    carrinho = session.get('carrinho', [])
    if not carrinho:
        return "Carrinho vazio."

    items = []
    for item in carrinho:
        preco_str = str(item['preco']).replace(',', '.')
        preco = round(float(preco_str), 2)
        quantidade = int(item.get('quantidade', 1))
        items.append({
            "title": item['nome'],
            "quantity": quantidade,
            "unit_price": preco,
            "currency_id": "BRL"
        })

    # <-- Adição do frete -->
    frete_info = session.get('frete')
    if frete_info:
        frete_valor = float(frete_info.get('valor', 0))
        if frete_valor > 0:
            items.append({
                "title": f"Frete - {frete_info.get('cidade', '')}/{frete_info.get('uf', '')}",
                "quantity": 1,
                "unit_price": round(frete_valor, 2),
                "currency_id": "BRL"
            })

    preference_data = {
        "items": items,
        "back_urls": {
            "success": "https://49f1e1aba724.ngrok-free.app/sucesso",
            "failure": "https://www.google.com",
            "pending": "https://www.google.com"
        },
        "auto_return": "approved"
    }

    try:
        preference_response = sdk.preference().create(preference_data)
        preference = preference_response.get("response", {})
        if "init_point" not in preference:
            return f"Erro: preferência inválida:<br><pre>{preference}</pre>"
        return redirect(preference["init_point"])
    except Exception as e:
        return f"Erro ao criar preferência:<br><pre>{str(e)}</pre>"

@app.route('/teste_email')
def teste_email():
    destinatario = request.args.get('email', EMAIL_REMETENTE)
    assunto = "Teste de envio de e-mail - Inture"
    mensagem_html = """
    <h2>Teste de envio de e-mail</h2>
    <p>Este é um teste para verificar se o envio de e-mails está funcionando corretamente com o Gmail.</p>
    <p>Se você recebeu este e-mail, está tudo certo!</p>
    """

    try:
        enviar_email(destinatario, assunto, mensagem_html)
        return f"E-mail de teste enviado com sucesso para {destinatario}!"
    except Exception as e:
        return f"Erro ao enviar e-mail de teste: {str(e)}"

@app.route('/sucesso')
def sucesso_pagamento():
    carrinho = session.get('carrinho', [])
    if not carrinho:
        return redirect(url_for('listar_produtos'))

    # Apenas redireciona para o formulário de entrega
    return render_template('formulario_entrega.html')

@app.route('/admin/pedidos')
def admin_pedidos():
    try:
        conn = conectar_db()
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM pedidos ORDER BY id DESC")
            pedidos = cursor.fetchall()

            total = len(pedidos)
            entregues = sum(1 for p in pedidos if p.get("entregue") == 1)
            pendentes = sum(1 for p in pedidos if not p.get("entregue"))
        conn.close()

        return render_template(
            'admin_pedidos.html',
            pedidos=pedidos,
            total=total,
            entregues=entregues,
            pendentes=pendentes
        )
    except Exception as e:
        return f"Erro ao buscar pedidos: {str(e)}"

@app.route('/calcular_frete')
def calcular_frete():
    cep = request.args.get('cep', '').strip()

    if len(cep) != 8 or not cep.isdigit():
        return jsonify({'erro': True, 'mensagem': 'CEP inválido.'})

    viacep_url = f'https://viacep.com.br/ws/{cep}/json/'

    try:
        r = requests.get(viacep_url)
        dados = r.json()

        if 'erro' in dados:
            return jsonify({'erro': True, 'mensagem': 'CEP não encontrado.'})

        estados_com_frete = {
            'SP': 10.00,
            'RJ': 12.00,
            'MG': 14.00,
            'RS': 15.00,
        }

        valor_frete = estados_com_frete.get(dados['uf'], 20.00)  # padrão
        prazo = 5 if dados['uf'] == 'SP' else 7

        # 👉 Salvar na sessão para uso posterior
        session['frete'] = {
            'valor': valor_frete,
            'prazo': prazo,
            'cidade': dados['localidade'],
            'uf': dados['uf']
        }

        return jsonify({
            'erro': False,
            'valor': valor_frete,
            'prazo': prazo,
            'cidade': dados['localidade'],
            'uf': dados['uf']
        })

    except Exception as e:
        return jsonify({'erro': True, 'mensagem': 'Erro ao calcular frete.'})

@app.route('/finalizar_pedido', methods=['POST'])
def finalizar_pedido():
    nome_cliente = request.form.get('nome')
    email = request.form.get('email')
    telefone = request.form.get('telefone')
    endereco = request.form.get('endereco')
    carrinho = session.get('carrinho', [])

    data_pedido = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    try:
        conn = conectar_db()
        with conn.cursor() as cursor:
            cursor.execute("""
                INSERT INTO pedidos (nome_cliente, email, telefone, endereco, data_pedido)
                VALUES (%s, %s, %s, %s, %s)
            """, (nome_cliente, email, telefone, endereco, data_pedido))
            pedido_id = cursor.lastrowid

            for item in carrinho:
                cursor.execute("""
                    INSERT INTO itens_pedido (pedido_id, nome_produto, preco)
                    VALUES (%s, %s, %s)
                """, (pedido_id, item['nome'], item['preco']))
            conn.commit()
        conn.close()

        session.pop('carrinho', None)

        # Enviar email de confirmação
        mensagem_html = f"""
        <h2>Olá, {nome_cliente}!</h2>
        <p>Seu pedido #{pedido_id} foi recebido com sucesso.</p>
        <p>Estamos Muito Felizes Por Fazer Parte Do nosso TIME RADIANTE.</p>
        <p><strong>Seu Endereço De Entrega Cadastrado Foi:</strong> {endereco}</p>
        <p><strong>Data do pedido:</strong> {data_pedido}</p>
        <p>Obrigado por comprar conosco!</p>
        <p>Em Breve Entraremos em Contato Para mais informações!</p>
        <p>Ou Entre Em Contato Via Whatsapp Para mais Informações ou alteraçoes no pedido</p>
        <p>61998070639</p>
        """
        enviar_email(email, "Confirmação do Pedido - Inture", mensagem_html)

        return render_template('sucesso.html', pedido_id=pedido_id)

    except Exception as e:
        erro_msg = f"Ocorreu um erro ao finalizar o pedido de {nome_cliente} ({email}):<br><pre>{str(e)}</pre>"

        mensagem_html_erro = f"""
        <h2>Olá, {nome_cliente}!</h2>
        <p>Infelizmente, não foi possível concluir seu pedido no momento.</p>
        <p>Por favor, tente novamente mais tarde ou entre em contato conosco.</p>
        <p><strong>Erro:</strong> {str(e)}</p>
        """
        enviar_email(email, "Falha no Pedido - Inture", mensagem_html_erro)

        enviar_email(EMAIL_REMETENTE, f"Erro ao processar pedido de {nome_cliente}", erro_msg)

        return f"Erro ao salvar pedido: {str(e)}"

if __name__ == '__main__':
    app.run(debug=True)
