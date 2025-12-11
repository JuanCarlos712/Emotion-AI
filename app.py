import os
import uuid
import cv2
from flask import Flask, request, jsonify, send_from_directory, render_template
from flask_cors import CORS
import traceback

# Importar función de procesamiento
try:
    from utils import process_image
    print("✅ Módulo utils importado correctamente")
except ImportError as e:
    print(f"❌ Error importando utils: {e}")
    # Función de respaldo
    def process_image(image_path):
        return {
            "message": "Modulo de procesamiento no disponible",
            "images": [],
            "emotion": "neutral"
        }

app = Flask(__name__)
CORS(app)

# Configuración para Render
UPLOAD_FOLDER = '/tmp/uploads' if 'RENDER' in os.environ else 'imagenesCliente'
PROCESSED_FOLDER = '/tmp/processed' if 'RENDER' in os.environ else 'processed_images'

# Crear carpetas necesarias
for folder in [UPLOAD_FOLDER, PROCESSED_FOLDER]:
    os.makedirs(folder, exist_ok=True)
    print(f"📁 Carpeta creada/verificada: {folder}")

# Configuración de la aplicación
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['PROCESSED_FOLDER'] = PROCESSED_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB límite

# Lista de extensiones permitidas
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'bmp'}

def allowed_file(filename):
    """Verifica si el archivo tiene una extensión permitida."""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def resize_image(image_path, max_width=1200, quality=85):
    """
    Redimensiona una imagen si es muy grande y optimiza su calidad.
    """
    try:
        img = cv2.imread(image_path)
        if img is None:
            return False
            
        height, width = img.shape[:2]
        
        # Solo redimensionar si es necesario
        if width > max_width:
            aspect_ratio = height / width
            new_width = max_width
            new_height = int(new_width * aspect_ratio)
            
            # Redimensionar manteniendo aspecto
            resized_img = cv2.resize(
                img, 
                (new_width, new_height), 
                interpolation=cv2.INTER_AREA
            )
            
            # Guardar con compresión optimizada
            cv2.imwrite(
                image_path, 
                resized_img, 
                [cv2.IMWRITE_JPEG_QUALITY, quality]
            )
            print(f"📐 Imagen redimensionada: {width}x{height} -> {new_width}x{new_height}")
            return True
        return True
    except Exception as e:
        print(f"❌ Error redimensionando imagen: {e}")
        return False

@app.route('/')
def index():
    """Página principal."""
    return render_template('index.html')

@app.route('/health')
def health_check():
    """Endpoint para verificar salud de la aplicación."""
    return jsonify({
        "status": "healthy",
        "service": "emociones-app",
        "upload_folder": app.config['UPLOAD_FOLDER'],
        "processed_folder": app.config['PROCESSED_FOLDER']
    })

@app.route('/upload', methods=['POST'])
def upload_image():
    """Endpoint para subir y procesar imágenes."""
    try:
        # Verificar si se envió archivo
        if 'image' not in request.files:
            return jsonify({
                "error": "No se encontró ninguna imagen",
                "success": False
            }), 400
        
        file = request.files['image']
        
        # Verificar si se seleccionó archivo
        if file.filename == '':
            return jsonify({
                "error": "No se seleccionó ningún archivo",
                "success": False
            }), 400
        
        # Verificar extensión
        if not allowed_file(file.filename):
            return jsonify({
                "error": f"Extensión no permitida. Use: {', '.join(ALLOWED_EXTENSIONS)}",
                "success": False
            }), 400
        
        # Generar nombre único
        file_extension = os.path.splitext(file.filename)[1]
        unique_filename = f"{uuid.uuid4()}{file_extension}"
        temp_file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        
        print(f"📤 Subiendo archivo: {unique_filename}")
        
        # Guardar archivo temporalmente
        file.save(temp_file_path)
        
        # Redimensionar si es necesario
        if not resize_image(temp_file_path):
            return jsonify({
                "error": "Error procesando la imagen",
                "success": False
            }), 500
        
        # Procesar la imagen
        print(f"⚙️ Procesando imagen: {unique_filename}")
        result = process_image(temp_file_path)
        
        # Verificar si hay imágenes procesadas
        if not result.get("images"):
            return jsonify({
                "error": "No se pudieron generar imágenes procesadas",
                "success": False
            }), 500
        
        # Guardar imágenes procesadas
        processed_images_urls = []
        for idx, img_data in enumerate(result["images"]):
            if idx >= 5:  # Máximo 5 imágenes
                break
                
            processed_image_name = f"processed_image_{idx}.jpg"
            processed_image_path = os.path.join(
                app.config['PROCESSED_FOLDER'], 
                processed_image_name
            )
            
            # Guardar imagen procesada
            try:
                with open(processed_image_path, "wb") as f:
                    f.write(img_data)
                processed_images_urls.append(f"/processed_images/{processed_image_name}")
            except Exception as e:
                print(f"❌ Error guardando imagen {idx}: {e}")
                continue
        
        # Limpiar archivo temporal después de procesar
        try:
            if os.path.exists(temp_file_path):
                os.remove(temp_file_path)
                print(f"🗑️ Archivo temporal eliminado: {unique_filename}")
        except:
            pass
        
        return jsonify({
            "success": True,
            "message": result.get("message", "Imágenes procesadas correctamente"),
            "emotion": result.get("emotion", "neutral"),
            "images": processed_images_urls,
            "original_filename": file.filename
        })
        
    except Exception as e:
        print(f"❌ Error en upload_image: {str(e)}")
        print(traceback.format_exc())
        return jsonify({
            "error": f"Error interno del servidor: {str(e)}",
            "success": False
        }), 500

@app.route('/processed_images/<filename>')
def send_processed_image(filename):
    """Sirve imágenes procesadas."""
    try:
        return send_from_directory(app.config['PROCESSED_FOLDER'], filename)
    except Exception as e:
        print(f"❌ Error sirviendo imagen procesada: {e}")
        return jsonify({"error": "Imagen no encontrada"}), 404

@app.route('/imagenesCliente/<filename>')
def send_cliente_image(filename):
    """Sirve imágenes originales del cliente."""
    try:
        return send_from_directory(app.config['UPLOAD_FOLDER'], filename)
    except Exception as e:
        print(f"❌ Error sirviendo imagen cliente: {e}")
        return jsonify({"error": "Imagen no encontrada"}), 404

@app.route('/historico_imagenes')
def ver_historico():
    """Obtiene lista de imágenes subidas."""
    try:
        imagenes = []
        if os.path.exists(app.config['UPLOAD_FOLDER']):
            for filename in os.listdir(app.config['UPLOAD_FOLDER']):
                if filename.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp')):
                    imagenes.append(f"/imagenesCliente/{filename}")
        
        return jsonify({
            "success": True,
            "imagenes": imagenes,
            "total": len(imagenes)
        })
    except Exception as e:
        print(f"❌ Error obteniendo histórico: {e}")
        return jsonify({
            "success": False,
            "error": str(e),
            "imagenes": []
        }), 500

@app.route('/reprocesar', methods=['POST'])
def reprocesar_imagen():
    """Reprocesa una imagen existente."""
    try:
        data = request.get_json()
        image_url = data.get('imageUrl')
        
        if not image_url:
            return jsonify({
                "error": "No se proporcionó ninguna imagen",
                "success": False
            }), 400
        
        image_name = os.path.basename(image_url)
        image_path = os.path.join(app.config['UPLOAD_FOLDER'], image_name)
        
        if not os.path.exists(image_path):
            return jsonify({
                "error": "La imagen no existe",
                "success": False
            }), 404
        
        # Reprocesar la imagen
        result = process_image(image_path)
        
        # Guardar imágenes procesadas
        processed_images_urls = []
        for idx, img_data in enumerate(result["images"]):
            if idx >= 5:
                break
                
            processed_image_name = f"processed_image_{idx}.jpg"
            processed_image_path = os.path.join(
                app.config['PROCESSED_FOLDER'], 
                processed_image_name
            )
            
            try:
                with open(processed_image_path, "wb") as f:
                    f.write(img_data)
                processed_images_urls.append(f"/processed_images/{processed_image_name}")
            except Exception as e:
                print(f"❌ Error guardando imagen reprocesada {idx}: {e}")
                continue
        
        return jsonify({
            "success": True,
            "message": result.get("message", "Imagen reprocesada correctamente"),
            "emotion": result.get("emotion", "neutral"),
            "images": processed_images_urls
        })
        
    except Exception as e:
        print(f"❌ Error en reprocesar_imagen: {e}")
        return jsonify({
            "error": f"Error interno: {str(e)}",
            "success": False
        }), 500

@app.route('/eliminar_imagen', methods=['POST'])
def eliminar_imagen():
    """Elimina una imagen del servidor."""
    try:
        data = request.get_json()
        image_url = data.get('imageUrl')
        
        if not image_url:
            return jsonify({
                'success': False, 
                'message': 'No se proporcionó una URL de imagen'
            }), 400
        
        image_name = os.path.basename(image_url)
        image_path = os.path.join(app.config['UPLOAD_FOLDER'], image_name)
        
        if not os.path.exists(image_path):
            return jsonify({
                'success': False, 
                'message': 'La imagen no existe en el servidor'
            }), 404
        
        # Eliminar el archivo
        os.remove(image_path)
        print(f"🗑️ Imagen eliminada: {image_name}")
        
        return jsonify({
            'success': True, 
            'message': 'Imagen eliminada con éxito'
        }), 200
        
    except Exception as e:
        print(f"❌ Error eliminando imagen: {e}")
        return jsonify({
            'success': False, 
            'message': str(e)
        }), 500

@app.errorhandler(404)
def not_found(error):
    """Manejo de errores 404."""
    return jsonify({
        "error": "Endpoint no encontrado",
        "success": False
    }), 404

@app.errorhandler(500)
def internal_error(error):
    """Manejo de errores 500."""
    return jsonify({
        "error": "Error interno del servidor",
        "success": False
    }), 500

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    
    print(f"🚀 Iniciando aplicación en puerto {port}")
    print(f"📁 Carpeta de uploads: {app.config['UPLOAD_FOLDER']}")
    print(f"📁 Carpeta procesada: {app.config['PROCESSED_FOLDER']}")
    
    app.run(host='0.0.0.0', port=port, debug=debug)