
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
import mysql.connector

app = Flask(__name__)
app.secret_key = "atelie_iris_chave_secreta"


def conectar_banco():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="senai105",
        database="atelie_iris"
    )


@app.route("/")
def inicio():
    return render_template("forms.html")


@app.route("/salvar_cliente", methods=["POST"])
def salvar_cliente():
    return redirect(url_for("home"))


@app.route("/home")
def home():
    return render_template("index.html")


@app.route("/pedidos", methods=["GET", "POST"])
def pedidos():
    conexao = conectar_banco()
    cursor = conexao.cursor(dictionary=True)

    try:
        cursor.execute("SELECT * FROM pedidos")
        lista_pedidos = cursor.fetchall()

        return render_template(
            "pedidos.html",
            pedidos=lista_pedidos
        )

    finally:
        cursor.close()
        conexao.close()


@app.route("/detalhes/<int:produto_id>")
def detalhes_vestido(produto_id):
    conexao = conectar_banco()
    cursor = conexao.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT * FROM produto WHERE produto_id = %s",
            (produto_id,)
        )

        vestido = cursor.fetchone()

        if not vestido:
            flash("Vestido não encontrado.")
            return redirect(url_for("home"))

        return render_template(
            "detalhes_vestido.html",
            vestido=vestido
        )

    finally:
        cursor.close()
        conexao.close()


@app.route("/adicionar_carrinho", methods=["POST"])
def adicionar_carrinho():

    ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"

    conexao = conectar_banco()
    cursor = conexao.cursor(dictionary=True)

    try:
        produto_id = request.form.get("produto_id")
        modelo = request.form.get("modelo")
        tamanho = request.form.get("tamanho")

        if produto_id:
            cursor.execute(
                """
                SELECT produto_id, modelo, valor
                FROM produto
                WHERE produto_id = %s
                """,
                (produto_id,)
            )

        elif modelo:
            cursor.execute(
                """
                SELECT produto_id, modelo, valor
                FROM produto
                WHERE modelo = %s
                LIMIT 1
                """,
                (modelo,)
            )

        else:
            flash("Não foi possível identificar o vestido.")
            return redirect(request.referrer or url_for("home"))

        produto = cursor.fetchone()

        if not produto:
            flash("Vestido não encontrado.")
            return redirect(request.referrer or url_for("home"))

        if not tamanho:
            flash("Selecione um tamanho para o vestido.")
            return redirect(request.referrer or url_for("home"))

        nome = produto["modelo"]
        preco = produto["valor"]
        produto_id = produto["produto_id"]

        cursor.execute(
            
            """
            SELECT c.carrinho_id, c.quantidade
            FROM carrinho c
            INNER JOIN produto p ON c.produto_id = p.produto_id
             WHERE c.produto_id = %s AND p.tamanho = %s
            LIMIT 1
            """,
            (produto_id, tamanho)
        )

        item_existente = cursor.fetchone()

        if item_existente:
            cursor.execute(
                """
                UPDATE carrinho
                SET quantidade = quantidade + 1
                WHERE carrinho_id = %s
                """,
                (item_existente["carrinho_id"],)
            )

        else:
            cursor.execute(
                """
                INSERT INTO carrinho
                (produto, preco, quantidade, produto_id)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    nome,
                    preco,
                    1,
                    produto_id,
                )
            )

        conexao.commit()

        if ajax:
            return jsonify(
                success=True,
                message="Vestido adicionado ao carrinho!",
                redirect=url_for("carrinho")
            )

        flash("Vestido adicionado ao carrinho!")
        return redirect(url_for("carrinho"))

    except mysql.connector.Error as erro:
        conexao.rollback()

        if ajax:
            return jsonify(
                success=False,
                message=f"Erro ao adicionar ao carrinho: {erro}"
            ), 500

        flash(f"Erro ao adicionar ao carrinho: {erro}")
        return redirect(request.referrer or url_for("home"))

    finally:
        cursor.close()
        conexao.close()


@app.route("/carrinho")
def carrinho():
    conexao = conectar_banco()
    cursor = conexao.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                c.carrinho_id,
                c.produto,
                c.preco,
                c.quantidade,
                c.produto_id,
                p.tamanho
            FROM carrinho c
            INNER JOIN produto p ON c.produto_id = p.produto_id
            ORDER BY c.carrinho_id DESC
            """
        )

        itens = cursor.fetchall()

        total = sum(
            item["preco"] * item["quantidade"]
            for item in itens
        )

        return render_template(
            "carrinho.html",
            itens=itens,
            total=total
        )

    finally:
        cursor.close()
        conexao.close()


@app.route("/remover_carrinho/<int:item_id>", methods=["POST"])
def remover_carrinho(item_id):
    conexao = conectar_banco()
    cursor = conexao.cursor()

    try:
        cursor.execute(
            "DELETE FROM carrinho WHERE carrinho_id = %s",
            (item_id,)
        )
        conexao.commit()

    finally:
        cursor.close()
        conexao.close()

    return redirect(url_for("carrinho"))


@app.route("/limpar_carrinho", methods=["POST"])
def limpar_carrinho():
    conexao = conectar_banco()
    cursor = conexao.cursor()

    try:
        cursor.execute("DELETE FROM carrinho")
        conexao.commit()

    finally:
        cursor.close()
        conexao.close()

    return redirect(url_for("carrinho"))


@app.route("/debutante")
def debutante():
    return render_template("debutante.html")


@app.route("/noiva")
def noiva():
    return render_template("noiva.html")


@app.route("/festa")
def festa():
    return render_template("festa.html")


# ==========================================
# FINALIZAR COMPRA
# ==========================================

@app.route("/finalizar_compra", methods=["GET", "POST"])
def finalizar_compra():

    conexao = conectar_banco()
    cursor = conexao.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                c.carrinho_id,
                c.produto,
                c.preco,
                c.quantidade,
                c.produto_id,
                p.imagem AS imagem
            FROM carrinho c
            LEFT JOIN produto p
                ON c.produto_id = p.produto_id
            ORDER BY c.carrinho_id DESC
        """)

        itens = cursor.fetchall()

        if not itens:
            flash("Seu carrinho está vazio.")
            return redirect(url_for("carrinho"))

        # Calcula o valor total da compra.
        total = sum(
            float(item["preco"]) * item["quantidade"]
            for item in itens
        )

        # Calcula a quantidade total de vestidos.
        quantidade_itens = sum(
            int(item["quantidade"])
            for item in itens
        )

        if request.method == "POST":

            nome = request.form.get("nome", "").strip()
            endereco = request.form.get("endereco", "").strip()
            pagamento_escolhido = request.form.get("pagamento", "")

            if not nome or not endereco:
                flash("Preencha todos os dados para entrega.")
                return redirect(url_for("finalizar_compra"))

            if pagamento_escolhido not in ["Pix", "Cartão"]:
                flash("Selecione uma forma de pagamento.")
                return redirect(url_for("finalizar_compra"))

            codigo_pix = "CODIGO-PIX-FICTICIO-ATELIE-IRIS"

            session["compra_pendente"] = {
                "nome": nome,
                "endereco": endereco,
                "pagamento": pagamento_escolhido,
                "total": total,
                "quantidade_itens": quantidade_itens,
                "codigo_pix": (
                    codigo_pix
                    if pagamento_escolhido == "Pix"
                    else None
                )
            }

            return redirect(url_for("pagamento"))

        return render_template(
            "finalizar_compra.html",
            itens=itens,
            total=total
        )

    finally:
        cursor.close()
        conexao.close()


# ==========================================
# PÁGINA DE PAGAMENTO
# ==========================================


@app.route("/pagamento", methods=["GET", "POST"])
def pagamento():

    compra = session.get("compra_pendente")

    if not compra:
        flash("Não existe uma compra aguardando pagamento.")
        return redirect(url_for("home"))

    if compra.get("pagamento") not in ["Pix", "Cartão"]:
        flash("Forma de pagamento inválida.")
        return redirect(url_for("finalizar_compra"))

    if request.method == "POST":

        if compra.get("pagamento") == "Cartão":

            tipo_cartao = request.form.get("tipo_cartao", "").strip()
            parcelas_recebidas = request.form.get("parcelas", "1")

            if tipo_cartao not in ["Débito", "Crédito"]:
                flash("Selecione débito ou crédito.")
                return redirect(url_for("pagamento"))

            try:
                parcelas = int(parcelas_recebidas)
            except (ValueError, TypeError):
                flash("Selecione uma quantidade válida de parcelas.")
                return redirect(url_for("pagamento"))

            if tipo_cartao == "Débito":
                parcelas = 1

            elif parcelas < 1 or parcelas > 12:
                flash("Selecione entre 1 e 12 parcelas.")
                return redirect(url_for("pagamento"))

            compra["tipo_cartao"] = tipo_cartao
            compra["parcelas"] = parcelas

        else:
            compra.pop("tipo_cartao", None)
            compra.pop("parcelas", None)

        session["compra_pendente"] = compra
        session.modified = True

        conexao = conectar_banco()
        cursor = conexao.cursor()

        try:
            cursor.execute("DELETE FROM carrinho")
            conexao.commit()

        except mysql.connector.Error:
            conexao.rollback()
            flash("Não foi possível concluir a simulação.")
            return redirect(url_for("pagamento"))

        finally:
            cursor.close()
            conexao.close()

        session["compra_finalizada"] = compra
        session.pop("compra_pendente", None)

        return redirect(url_for("compra_finalizada"))

    return render_template(
        "pagamento.html",
        compra=compra
    )


# ==========================================
# COMPRA FINALIZADA
# ==========================================

@app.route("/compra_finalizada")
def compra_finalizada():

    compra = session.get("compra_finalizada")

    if not compra:
        flash("Nenhuma compra finalizada foi encontrada.")
        return redirect(url_for("home"))

    return render_template(
        "compra_finalizada.html",
        compra=compra
    )


if __name__ == "__main__":
    app.run(debug=True)
