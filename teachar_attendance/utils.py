from school_attendance.utils import debug_log  # batch 5
# import cv2
# import numpy as np
# import face_recognition

# face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

# def detect_face(image):
#     """Detects and extracts a face from an image using Haar Cascade."""
#     gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
#     faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))
#     if len(faces) == 0:
#         return None
#     x, y, w, h = faces[0]
#     face = image[y:y + h, x:x + w]
#     return cv2.resize(face, (100, 100))  # Resize for uniformity

# def compare_faces(encoding1, encoding2, tolerance=0.6):
#     """
#     Compares two face encodings for similarity.

#     Args:
#         encoding1 (numpy.ndarray): First face encoding.
#         encoding2 (numpy.ndarray): Second face encoding.
#         tolerance (float): Matching tolerance (lower is stricter, default is 0.6).

#     Returns:
#         bool: True if faces match, False otherwise.
#     """
#     # The tolerance is correctly handled here
#     return face_recognition.compare_faces([encoding1], encoding2, tolerance=tolerance)[0]

# def detect_and_encode_face(image):
#     """
#     Detects and encodes a face using face_recognition.

#     Args:
#         image (numpy.ndarray): Input image (RGB format).

#     Returns:
#         numpy.ndarray: Face encoding or None if no face is detected.
#     """
#     rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
#     face_locations = face_recognition.face_locations(rgb_image)
#     if not face_locations:
#         return None
#     return face_recognition.face_encodings(rgb_image, face_locations)[0]


import numpy as np
from school_class_teacher.models import teacherProfile
import cv2
import face_recognition



# Initialize face detector (Haar Cascade for basic detection)
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

def detect_face(image):
    """Detects and extracts a face from an image using Haar Cascade."""
    try:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))
        if len(faces) == 0:
            return None
        x, y, w, h = faces[0]
        face = image[y:y + h, x:x + w]
        return cv2.resize(face, (100, 100))  # Resize for uniformity
    except Exception as e:
        debug_log(f"Error in face detection: {str(e)}")
        return None

def encode_face(image):
    """Encodes a face into a vector using face_recognition."""
    try:
        rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)  # Convert to RGB
        face_locations = face_recognition.face_locations(rgb_image)
        if not face_locations:
            return None
        face_encoding = face_recognition.face_encodings(rgb_image, face_locations)[0]
        return face_encoding
    except Exception as e:
        debug_log(f"Error in face encoding: {str(e)}")
        return None

def compare_faces(encoding1, encoding2, tolerance=0.6):
    """
    Compares two face encodings for similarity.

    Args:
        encoding1 (numpy.ndarray): First face encoding.
        encoding2 (numpy.ndarray): Second face encoding.
        tolerance (float): Matching tolerance (lower is stricter, default is 0.6). 

    Returns:
        bool: True if faces match, False otherwise.
    """
    try:
        return face_recognition.compare_faces([encoding1], encoding2, tolerance=tolerance)[0]
    except Exception as e:
        debug_log(f"Error comparing faces: {str(e)}")
        return False

def detect_and_encode_face(image):
    """
    Detects and encodes a face using face_recognition.

    Args:
        image (numpy.ndarray): Input image (RGB format).

    Returns:
        numpy.ndarray: Face encoding or None if no face is detected.
    """
    try:
        rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        face_locations = face_recognition.face_locations(rgb_image)
        if not face_locations:
            return None
        return face_recognition.face_encodings(rgb_image, face_locations)[0]
    except Exception as e:
        debug_log(f"Error in face encoding: {str(e)}")
        return None


def create_co_record(employee_id, co_date, in_time, out_time):
    # Create the new CO record
    employee = teacherProfile.objects.get(id=employee_id)
    
    # Create the EmployeeCODates record
    co_record = teacherProfile.objects.create(
        employee=employee,
        co_date=co_date,
        in_time=in_time,
        out_time=out_time,
        co_status='CO',
    )
    
    # Update the no_compensatory_Off field for the employee
    employee.update_no_compensatory_off()

    return co_record