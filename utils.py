import cv2
from PIL import Image, ImageEnhance
import numpy as np
from deepface import DeepFace

def process_image(image_path):
    """
    Procesa una imagen para detectar emociones y generar versiones modificadas.
    """
    try:
        # Leer la imagen
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError("No se pudo leer la imagen")
        
        # Convertir a escala de grises
        gray_image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Convertir la imagen en escala de grises a BGR para poder dibujar en color
        gray_image_bgr = cv2.cvtColor(gray_image, cv2.COLOR_GRAY2BGR)
        
        # Detectar los puntos faciales con OpenCV
        points = detect_face_points_opencv(gray_image, gray_image_bgr)
        
        # Generar imágenes modificadas
        images = generate_modified_images(gray_image_bgr, points)
        
        # Detectar la emoción de la imagen
        emotion = detect_emotion(image)
        
        # Escribir la emoción solo en la imagen original
        if images:
            images[0] = write_emotion_on_image(images[0], emotion)
        
        # Guardar las imágenes generadas en un buffer de memoria
        processed_images = []
        for idx, img in enumerate(images):
            img_byte_arr = image_to_bytes(img)
            if img_byte_arr:
                processed_images.append(img_byte_arr)
        
        return {
            "message": "Imagen procesada correctamente", 
            "images": processed_images,
            "emotion": emotion
        }
        
    except Exception as e:
        print(f"Error en process_image: {str(e)}")
        # Retornar imágenes de respaldo
        backup_images = generate_backup_images()
        return {
            "message": f"Error en procesamiento: {str(e)}", 
            "images": backup_images,
            "emotion": "neutral"
        }

def detect_face_points_opencv(gray_image, output_image):
    """
    Detección facial con OpenCV (Haar Cascade) - Alternativa a MediaPipe
    """
    points = []
    
    try:
        # Cargar el clasificador Haar para detección facial
        face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        
        # Detectar rostros
        faces = face_cascade.detectMultiScale(gray_image, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))
        
        for (x, y, w, h) in faces:
            # Puntos aproximados para características faciales
            
            # Ojos
            eye_y = y + h // 3
            left_eye = (x + w // 4, eye_y)
            right_eye = (x + 3 * w // 4, eye_y)
            points.extend([left_eye, right_eye])
            
            # Nariz
            nose_x = x + w // 2
            nose_y = y + h // 2
            nose_point = (nose_x, nose_y)
            points.append(nose_point)
            
            # Boca
            mouth_y = y + 2 * h // 3
            mouth_left = (x + w // 3, mouth_y)
            mouth_right = (x + 2 * w // 3, mouth_y)
            points.extend([mouth_left, mouth_right])
            
            # Dibujar puntos en la imagen de salida
            for (px, py) in [left_eye, right_eye, nose_point, mouth_left, mouth_right]:
                size = max(3, int(w * 0.02))  # Tamaño proporcional al rostro
                color = (0, 0, 255)  # Rojo en BGR
                thickness = 2
                
                # Dibujar X en cada punto
                cv2.line(output_image, 
                        (px - size, py - size), 
                        (px + size, py + size), 
                        color, thickness)
                cv2.line(output_image, 
                        (px - size, py + size), 
                        (px + size, py - size), 
                        color, thickness)
        
        # Dibujar rectángulo alrededor del rostro
        for (x, y, w, h) in faces:
            cv2.rectangle(output_image, (x, y), (x+w, y+h), (255, 0, 0), 2)
            
    except Exception as e:
        print(f"Error en detección facial: {str(e)}")
    
    return points

def generate_modified_images(base_image, points):
    """
    Genera versiones modificadas de la imagen.
    """
    images = []
    
    try:
        # 1. Imagen original con puntos faciales
        images.append(base_image.copy())
        
        # 2. Imagen girada 180 grados
        rotated = cv2.rotate(base_image.copy(), cv2.ROTATE_180)
        images.append(rotated)
        
        # 3. Imagen volteada horizontalmente (espejo)
        flipped = cv2.flip(base_image.copy(), 1)
        images.append(flipped)
        
        # 4. Imagen con brillo ajustado
        brightened = adjust_brightness(base_image.copy(), 1.5)
        images.append(brightened)
        
        # 5. Imagen con contraste mejorado
        contrasted = enhance_contrast(base_image.copy())
        images.append(contrasted)
        
    except Exception as e:
        print(f"Error generando imágenes modificadas: {str(e)}")
        # Si hay error, retornar al menos la imagen original
        images = [base_image.copy()] if len(images) == 0 else images
    
    return images

def adjust_brightness(image, factor):
    """
    Ajusta el brillo de una imagen.
    """
    try:
        # Convertir de BGR a RGB para PIL
        rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        pil_image = Image.fromarray(rgb_image)
        
        # Ajustar brillo
        enhancer = ImageEnhance.Brightness(pil_image)
        bright_image = enhancer.enhance(factor)
        
        # Convertir de vuelta a BGR
        return cv2.cvtColor(np.array(bright_image), cv2.COLOR_RGB2BGR)
    except:
        return image

def enhance_contrast(image):
    """
    Mejora el contraste de una imagen.
    """
    try:
        # Convertir a LAB
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        
        # Separar canales
        l, a, b = cv2.split(lab)
        
        # Aplicar CLAHE al canal L (luminancia)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        l = clahe.apply(l)
        
        # Fusionar canales y convertir de vuelta a BGR
        enhanced_lab = cv2.merge([l, a, b])
        return cv2.cvtColor(enhanced_lab, cv2.COLOR_LAB2BGR)
    except:
        return image

def image_to_bytes(image):
    """
    Convierte una imagen OpenCV a bytes JPEG.
    """
    try:
        # Codificar la imagen como JPEG
        is_success, img_encoded = cv2.imencode('.jpg', image, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if is_success:
            return img_encoded.tobytes()
    except Exception as e:
        print(f"Error convirtiendo imagen a bytes: {str(e)}")
    return None

def detect_emotion(image):
    """
    Detecta la emoción dominante en una imagen usando DeepFace.
    """
    try:
        # Convertir BGR a RGB para DeepFace
        rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        
        # Analizar emoción
        analysis = DeepFace.analyze(
            rgb_image, 
            actions=['emotion'], 
            enforce_detection=False,
            silent=True
        )
        
        if analysis and len(analysis) > 0:
            return analysis[0].get('dominant_emotion', 'neutral')
        else:
            return 'neutral'
            
    except Exception as e:
        print(f"Error detectando emoción: {str(e)}")
        return 'neutral'

def write_emotion_on_image(image, emotion):
    """
    Escribe la emoción detectada en la imagen.
    """
    try:
        # Configuración del texto
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 1.2
        thickness = 3
        color = (0, 255, 0)  # Verde en BGR
        
        # Obtener tamaño del texto
        (text_width, text_height), baseline = cv2.getTextSize(
            emotion.upper(), font, font_scale, thickness
        )
        
        # Calcular posición (centro inferior)
        x = (image.shape[1] - text_width) // 2
        y = image.shape[0] - 20
        
        # Agregar fondo al texto para mejor legibilidad
        cv2.rectangle(
            image, 
            (x - 10, y - text_height - 10), 
            (x + text_width + 10, y + 10), 
            (0, 0, 0), 
            -1
        )
        
        # Dibujar texto
        cv2.putText(
            image, 
            emotion.upper(), 
            (x, y), 
            font, 
            font_scale, 
            color, 
            thickness, 
            cv2.LINE_AA
        )
        
    except Exception as e:
        print(f"Error escribiendo emoción en imagen: {str(e)}")
    
    return image

def generate_backup_images():
    """
    Genera imágenes de respaldo en caso de error.
    """
    backup_images = []
    try:
        # Crear una imagen simple de respaldo
        for i in range(5):
            img = np.zeros((300, 300, 3), dtype=np.uint8)
            img.fill(240)  # Fondo gris claro
            
            # Agregar texto
            cv2.putText(img, f"Imagen {i+1}", (50, 150), 
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
            
            # Convertir a bytes
            _, img_encoded = cv2.imencode('.jpg', img)
            backup_images.append(img_encoded.tobytes())
    except:
        pass
    
    return backup_images