from db import DBManager
from InvoiceDetailRepository import ResourceNotFoundError
from JWT_Manager import JWTManager
from flask import Flask, request, Response, jsonify
from autorization import Autorization

app = Flask(__name__)


@app.route("/liveness")
def liveness():
    return "<p>Hello World!</p>"


@app.route("/register", methods=["POST"])
def register():
    data = request.get_json()
    data_user_type = data.get('user_type')
    if (data.get('username') == None or data.get('password') == None) or data_user_type == None or data_user_type not in ["admin", "user"]:
        return Response("Please provide valid username, password, and user_type (admin or user)", status=400)
    else:
        user_type =  autorization.get_user_type(request.headers.get("Authorization"))
        if (data_user_type == "admin" and user_type == "admin") or (data_user_type == "user"):
            result = db_manager.insert_user(data.get('username'),data.get('password'), data.get('user_type'))
            user_id = result.id
        else:
            return Response("Only admins can create admin accounts. Also, users can only create user accounts.",status=403)
            
        token = jwt_manager.encode({'id':user_id})
        return jsonify(token=token)

@app.route("/login",methods=["POST"])
def login():
    data = request.get_json()
    if (data.get('username') == None or data.get('password') == None):
        return Response(status=400)
    else:
        user_id = db_manager.get_user(data.get('username'),data.get('password'))
        if user_id == None:
            return Response("Invalid credentials", status=401)
        else:
            token = jwt_manager.encode({'id':user_id})
            if token is None:
                return Response("Token generation failed", status=500)
            return jsonify(token=token)

@app.route("/me")
def me():
    user_id = autorization.get_user_by_token(request.headers.get("Authorization"))
    if user_id is None:
        return Response("Unauthorized", status=401)
    user = db_manager.get_user_by_id(user_id)
    if user is None:
        return Response("User not found", status=404)
    return jsonify(id=user_id, username = user.username, user_type = user.user_type)



@app.route("/product", methods=["POST"])
def post_product():
    if not request.is_json:
        return Response("Request must be in JSON format", status=400)
    data = request.get_json()
    if data is None:
        return Response("Invalid JSON", status=400)
    if (data.get('name') == None or data.get('price') == None 
        or data.get('entry_date') == None or data.get('quantity') == None):
        return Response("Missing required fields", status=400)
    else:
        token = request.headers.get("Authorization")
        user_id = autorization.get_user_by_token(token)
        if user_id is None:
            return Response("Unauthorized", status=401)
        user_type = autorization.get_user_type(token)
        if user_type == "admin":
            result = db_manager.insert_product(data.get('name'),
                                      data.get('price'),
                                      data.get('entry_date'),
                                      data.get('quantity')
                                      )
            product_id = result.id
            return jsonify(id=product_id)
        else:
            return Response("User must be an admin", status=403)


@app.route("/product/<int:product_id>",methods=["PUT"])
def update_product(product_id):
    if not request.is_json:
        return Response("Request must be in Json format",status=400)
    data = request.get_json()
    user_type = autorization.get_user_type(
        request.headers.get("Authorization")
        )
    if data is None:
        return Response("Invalid Json",status=400)

    if user_type == "admin":
        result = db_manager.update_product(product_id,**data)
        if result:
            return jsonify(id=product_id)
        else:
            return Response("Product not found",status=404)
    else:
        return Response("User must be an admin", status=403)

@app.route("/product/<int:product_id>",methods=["DELETE"])
def delete_product(product_id):
    token = request.headers.get("Authorization")
    user_id = autorization.get_user_by_token(token)
    if user_id is None:
        return Response("Unauthorized", status=401)
    user_type = autorization.get_user_type(token)
    if user_type == "admin":
        result = db_manager.delete_product(product_id)
        if result:
            return jsonify(id=product_id)
        else:
            return Response("Product not found",status=404)
    else:
        return Response("User must be an admin", status=403)

@app.route("/product",methods=["GET"])
def get_products():
    data = None
    if request.is_json:
        data = request.get_json()
    token = request.headers.get("Authorization")
    if token is None:
        return Response("Unauthorized", status=401)
    user_type = autorization.get_user_type(token)
    if user_type == "admin":
        if data is not None and len(data) > 0:
            result = db_manager.get_all_products(**data)
        else:
            result = db_manager.get_all_products()
        return jsonify([{
            "id": product.id,
            "name": product.name,
            "price": product.price,
            "entry_date": product.entry_date,
            "quantity": product.quantity
        } for product in result])
    elif user_type == "user":
        return Response("User must be an admin", status=403)
    else:
        return Response("Unauthorized", status=401)

@app.route("/invoice",methods=["POST"])
def post_invoice():
    if not request.is_json:
        return Response("Request must be JSON format.", status=400)
    data = request.get_json()
    if not data:
        return Response("JSON format is wrong",status=400)
    if data.get('invoice_date') == None or data.get('invoice_date') == "":
        return Response("Missing required data", status=400)
    else:
        user_id = autorization.get_user_by_token(
            request.headers.get("Authorization")
        )
        if user_id is not None:
            result = db_manager.insert_invoice(data.get('invoice_date'),user_id)
            invoice_id = result.id
            return jsonify(id=invoice_id)
        else:
            return Response("Unauthorized", status=401)


@app.route("/invoice",methods=["GET"])
def get_invoices():
    data = None
    if request.is_json:
        data = request.get_json()
    user_type = autorization.get_user_type(
        request.headers.get("Authorization")
    )
    if user_type == "admin":
        if data is not None and len(data) > 0:
            result = db_manager.get_all_invoices(**data)
        else:
            result = db_manager.get_all_invoices()
        print(result)
        print("admin")
        print(len(result))
        if result is not None and len(result) > 0:
            return jsonify([{
                "id": invoice.id,
                "invoice_date": invoice.invoice_date,
                "amount": invoice.amount,
                "user":invoice.user_id
            } for invoice in result])
        else:
            return Response("No Invoices found",status=404)
    else:
        user_id = autorization.get_user_by_token(
            request.headers.get("Authorization")
        )
        if user_id is not None:
            result = db_manager.get_invoice_by_user_id(user_id)
            print(result)
            print(len(result))
            if result is not None and len(result) > 0:
                return jsonify([{
                    "id": invoice.id,
                    "invoice_date": invoice.invoice_date,
                    "total": invoice.amount,
                    "user":user_id
                } for invoice in result])
            else:
                return Response(f"No Invoices for this user id {user_id}",status=404)
        else:
            return Response("Unauthorized", status=401)

@app.route("/invoice/<int:invoice_id>/items",methods=["POST"])
def post_invoice_detail(invoice_id):
    if not request.is_json:
        return Response("Request must be in Json format", status=400)
    data = request.get_json()
    if not data:
        return Response("Invalid Json format", status=400)
    items = data.get('items')
    if items is None:
        return Response("Missing required data", status=400)
    else:
        token = request.headers.get("Authorization")
        user_id = autorization.get_user_by_token(token)
        if user_id is None:
            return Response("Unauthorized", status=401)
        user_type = autorization.get_user_type(token)
        existing_invoice = db_manager.get_invoice_by_id(invoice_id)
        if user_type != "admin":
            if existing_invoice is None:
                return Response("Invoice not found", status=404)
            if existing_invoice.user_id != user_id:
                return Response("Forbidden", status=403)
        try:
            result = db_manager.insert_invoice_detail(invoice_id,items)
        except ResourceNotFoundError as error:
            return Response(str(error), status=404)
        except ValueError as error:
            return Response(str(error), status=400)
        if result is not None and not isinstance(result, str):
            return jsonify(result)
        elif isinstance(result, str):
            return Response(result, status=409)
        else:
            return Response("Invoice not found", status=404)

@app.route("/invoice/<int:invoice_id>/items",methods=["PUT"])
def replace_items(invoice_id: int):
    if not request.is_json:
        return Response("Request must be in Json format", status=400)
    data = request.get_json()
    if not data:
        return Response("Invalid Json data",status=400)
    items = data.get('items')
    if not items:
        return Response("Missing items from invoice",status=400)
    else:
        user_type = autorization.get_user_type(
                    request.headers.get("Authorization")
                )
        if user_type is None:
            return Response("Unauthorized", status=401)
        try:
            existing_invoice = db_manager.get_invoice_by_id(invoice_id)
        except ResourceNotFoundError as error:
            return Response(str(error), status=404)
        if existing_invoice is None:
            return Response("Invoice not found", status=404)
        if user_type != "admin":
            user_id = autorization.get_user_by_token(
                request.headers.get("Authorization")
                )
            if user_id is None or not existing_invoice.user_id == user_id:
                return Response("Unauthorized", status=403)
        try:
            result = db_manager.replace_invoice_detail(invoice_id,items)
        except ResourceNotFoundError as error:
            return Response(str(error), status=404)
        except ValueError as error:
            return Response(str(error), status=400)
        if result is not None and not isinstance(result, str):
            return jsonify(result)
        elif isinstance(result, str):
            return Response(result, status=409)
        else:
            return Response("Invoice not found", status=404)

@app.route("/invoice/<int:invoice_id>/items/<int:item_id>",methods=["PATCH"])
def update_invoice_item(invoice_id: int, item_id: int):
    if not request.is_json:
            return Response("Request must be in Json format", status=400)
    data = request.get_json()
    if not data:
        return Response("Invalid Json data",status=400)
    user_type = autorization.get_user_type(
                        request.headers.get("Authorization")
                    )

    if (invoice_id is not None and invoice_id != '') and (item_id is not None and item_id != ''):
        existing_invoice = db_manager.get_invoice_by_id(invoice_id)
        if existing_invoice is None:
            return Response("Invoice not found", status=404)
        if user_type != "admin":
            user_id = autorization.get_user_by_token(
                request.headers.get("Authorization")
                )
            if user_id is None or not existing_invoice.user_id == user_id:
                return Response("Unauthorized", status=403)

        product_id = data.get("product_id")
        quantity = data.get("quantity")
        print(f"product_id: {product_id}, quantity: {quantity}")
        if (product_id is None or product_id == '') and (quantity is None or quantity == ''):
            return Response("Missing required data", status=400)
        else:
            try:
                result = db_manager.update_invoice_detail(invoice_id, item_id, **data)
            except ResourceNotFoundError as error:
                return Response(str(error), status=404)
            except ValueError as error:
                return Response(str(error), status=400)
            if result is not None and not isinstance(result, str):
                return jsonify(result)
            elif isinstance(result, str):
                return Response(result, status=409)
    else:
        return Response("Missing required data", status=400)

        
@app.route("/invoice/<int:invoice_id>",methods=["DELETE"])
def delete_invoice(invoice_id):
    token = request.headers.get("Authorization")
    user_id = autorization.get_user_by_token(token)
    if user_id is None:
        return Response("Unauthorized", status=401)
    user_type = autorization.get_user_type(token)
    if user_type == "admin":
        result = db_manager.delete_invoice(invoice_id)
        if result == True:
            return jsonify(invoice_id)
        else:
            return Response("Invoice not found", status=404)
    else:
        return Response("User must be an admin", status=403)


@app.route("/invoice/<int:invoice_id>/items",methods=["GET"])
def get_invoice_items(invoice_id):
    token = request.headers.get("Authorization")
    if token is None:
        return Response("Unauthorized", status=401)
    user_type = autorization.get_user_type(token)
    existing_invoice = db_manager.get_invoice_by_id(invoice_id)
    if user_type != "admin":
        user_id = autorization.get_user_by_token(token)
        if user_id is None:
            return Response("Unauthorized", status=401)
        if existing_invoice is None:
            return Response("Invoice not found", status=404)
        if existing_invoice.user_id != user_id:
            return Response("Forbidden", status=403)
    try:
        result = db_manager.get_invoice_detail(invoice_id)
    except ResourceNotFoundError as error:
        return Response(str(error), status=404)
    if result is not None and len(result) > 0:
        return jsonify(result)
    else:
        return Response("Invoice not found", status=404)
    
    

    



if __name__ == "__main__":
    db_manager = DBManager()
    jwt_manager = JWTManager("private.pem","public.pem")
    autorization = Autorization(jwt_manager,db_manager)
    app.run(host="localhost",debug=True)