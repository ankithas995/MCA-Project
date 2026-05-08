
import argparse
import io
import cv2
from re import DEBUG, sub
from flask import *
from werkzeug.utils import secure_filename, send_from_directory
import os
from ultralytics import YOLO
from PIL import Image
import base64
import socket
from flask_mysqldb import MySQL
import numpy as np
app = Flask(__name__)

app.config['MYSQL_HOST']='localhost'
app.config['MYSQL_USER']='root' 
app.config['MYSQL_PASSWORD']='root'
app.config['MYSQL_DB']='bone_fracture_detection'
app.config['MYSQL_CURSORCLASS']='DictCursor'
app.config['TEMPLATES_AUTO_RELOAD'] = True
mysql=MySQL(app)

model = YOLO(model = 'best.pt')
#model = YOLO('best.pt')


ALLOWED_EXTENSIONS = set(['jpg', 'jpeg', 'png'])
PORT_NUMBER = 5000

class_name_aliases = {
    "elbow positive": "elbow positive",
    "fingers positive": "fingers positive",
    "forearm fracture": "forearm fracture",
    "humerus": "humerus fracture",
    "humerus fracture": "humerus fracture",
    "shoulder fracture": "shoulder fracture",
    "wrist positive": "wrist positive"
}

fracture_info = {
    "elbow positive": {
        "symptoms": "Pain, swelling, stiffness, and reduced range of motion.",
        "curable": "Yes, typically curable with immobilization or surgery depending on severity.",
        "dangerous": "Moderately dangerous; may cause nerve damage if untreated.",
        "healing_time": "6 to 8 weeks"
    },
    "fingers positive": {
        "symptoms": "Swelling, bruising, tenderness, and inability to move the finger.",
        "curable": "Yes, usually curable with splinting or minor surgery.",
        "dangerous": "Not very dangerous unless associated with joint dislocation.",
        "healing_time": "3 to 6 weeks"
    },
    "forearm fracture": {
        "symptoms": "Severe pain, swelling, deformity, and difficulty rotating the arm.",
        "curable": "Yes, often curable with casting or surgery.",
        "dangerous": "Can be dangerous if both bones are broken or nerves are affected.",
        "healing_time": "6 to 8 weeks"
    },
    "humerus fracture": {
        "symptoms": "Pain in the upper arm, swelling, and bruising.",
        "curable": "Yes, often with casting or surgery.",
        "dangerous": "May damage nearby blood vessels or nerves if displaced.",
        "healing_time": "8 to 12 weeks"
    },
    "shoulder fracture": {
        "symptoms": "Pain, swelling, limited motion, and deformity in the shoulder area.",
        "curable": "Yes, generally curable but may require surgery.",
        "dangerous": "Can be dangerous due to risk of joint complications.",
        "healing_time": "6 to 12 weeks"
    },
    "wrist positive": {
        "symptoms": "Pain, swelling, and tenderness near the wrist.",
        "curable": "Yes, usually with a cast or minor surgery.",
        "dangerous": "Low danger but untreated fractures may cause stiffness.",
        "healing_time": "4 to 8 weeks"
    }
}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.',1)[1].lower() in ALLOWED_EXTENSIONS


##def generate():
##    cap = cv2.VideoCapture(0)
##    while cap.isOpened():
##        success, frame = cap.read()
##
##        if success:
##            # Run YOLOv8 inference on the frame
##            results = model(frame)
##
##            # Visualize the results on the frame
##            annotated_frame = results[0].plot()
##
##            # Encode the frame as JPEG
##            ret, jpeg = cv2.imencode('.jpg', annotated_frame)
##
##            # Yield the JPEG data to Flask
##            yield (b'--frame\r\n'
##                   b'Content-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n')
##
##            key = cv2.waitKey(50) & 0xFF
##            if key == 27 or key == ord("q"):  # Terminate the loop on 'q' key
##                break
##
##    # Release the webcam and redirect to another page
##    cap.release()
##    cv2.destroyAllWindows()
##    return redirect(url_for('index'))  # Redirect to another page
         
@app.route('/')
@app.route('/first')
def first():
    return render_template("first.html")

##@app.route('/login')
##def login():
##    return render_template("login.html")

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method=='POST':
        email=request.form["email"]
        pwd=request.form["upass"]
        cur=mysql.connection.cursor()
        cur.execute("select * from user where email=%s and password=%s",(email,pwd))
        data=cur.fetchone()
        if data:
            session['logged_in']=True
            session['username']=data["username"]
            flash('Login Successful','success')
            return redirect(url_for('image'))
        else:
            flash('Invalid Login. Try Again','danger')
    return render_template("login.html")
#Registration  
@app.route('/register',methods=['POST','GET'])
def register():
    status=False
    if request.method=='POST':
        name=request.form["uname"]
        email=request.form["email"]
        pwd=request.form["upass"]
        cur=mysql.connection.cursor()
        cur.execute("insert into user(username,password,email) values(%s,%s,%s)",(name,pwd,email))
        mysql.connection.commit()
        cur.close()
        flash('Registration Successful. Login Here...','success')
        return redirect(url_for('login'))
    return render_template("register.html",status=status)


@app.route('/image')
def image():
    return render_template("image.html")


@app.route('/predict', methods=['POST'])
def predict():
    if 'file' not in request.files:
        return redirect(url_for('image'))

    file = request.files['file']
    if file.filename == '':
        return redirect(url_for('image'))

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        upl_img = Image.open(file)

        upl_img = np.array(upl_img)

        # Convert to grayscale (very important for X-rays)
        upl_img = cv2.cvtColor(upl_img, cv2.COLOR_RGB2GRAY)

        # Improve contrast
        upl_img = cv2.equalizeHist(upl_img)

        # Convert back to 3-channel (YOLO expects RGB)
        upl_img = cv2.cvtColor(upl_img, cv2.COLOR_GRAY2RGB)

        # Resize to training size
        upl_img = cv2.resize(upl_img, (640, 640))


        result = model.predict(
            source=upl_img,
            conf=0.10,   # try 0.05–0.15
            iou=0.5
        )[0]

        #result = model.predict(source=upl_img)[0]
        res_img = Image.fromarray(result.plot())
        image_byte_stream = io.BytesIO()
        res_img.save(image_byte_stream, format='PNG')
        image_byte_stream.seek(0)
        image_base64 = base64.b64encode(image_byte_stream.read()).decode('utf-8')

        # Get the predicted class
        detected_classes = result.names
        boxes = result.boxes
        if boxes is None or len(boxes) == 0:
            return render_template(
                'image.html',
                detection_results=image_base64,
                fracture_name="No fracture detected",
                symptoms="No visible fracture detected in the image.",
                curable="Not applicable",
                dangerous="Not applicable",
                healing_time="Not applicable"
            )
        predicted_class_id = int(boxes.cls[0])
        predicted_class_name = detected_classes[predicted_class_id].strip()
        # Normalize class name using alias map
        normalized_name = class_name_aliases.get(predicted_class_name, "Unknown")

        print("Predicted class ID:", predicted_class_id)
        print("Predicted class name:", predicted_class_name)

        # Lookup fracture info
        info = fracture_info.get(normalized_name, {
            "symptoms": "Not available",
            "curable": "Not available",
            "dangerous": "Not available",
            "healing_time": "Not available"
        })

        return render_template('image.html',
                               detection_results=image_base64,
                               fracture_name=normalized_name,
                               symptoms=info["symptoms"],
                               curable=info["curable"],
                               dangerous=info["dangerous"],
                               healing_time=info["healing_time"])

 

@app.route("/logout")
def logout():
	session.clear()
	flash('You are now logged out','success')
	return redirect(url_for('login'))
    
def get_ip_address_of_host():
    mySocket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        mySocket.connect(('10.255.255.255', 1))
        myIPLAN = mySocket.getsockname()[0]
    except:
        myIPLAN = '127.0.0.1'
    finally:
        mySocket.close()
    return myIPLAN

if __name__ == '__main__':
    global url
    app.secret_key='secret123'
    myIP = get_ip_address_of_host()
    url = 'http://' + myIP + ':5000'
    app.run(debug=False, host='0.0.0.0',port = 5000)
