import os
import hashlib
import socket
import mysql.connector as mssql
import os, sys
from time import sleep
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
import pickle
from sklearn.impute import SimpleImputer
from sklearn.metrics import confusion_matrix
import seaborn as sns
def getMachine_addr():
	os_type = sys.platform.lower()
	command = "wmic bios get serialnumber"
	return os.popen(command).read().replace("\n","").replace("	","").replace(" ","")

def getUUID_addr():
	os_type = sys.platform.lower()
	command = "wmic path win32_computersystemproduct get uuid"
	return os.popen(command).read().replace("\n","").replace("	","").replace(" ","")

def extract_command_result(key,string):
    substring = key
    index = string.find(substring)
    result = string[index + len(substring):]
    result = result.replace(" ","")
    result = result.replace("-","")
    return result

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
    
def save_model():
    global model
    model = '../model/yolov8s.pt'
    if os.path.exists(model):
        return True
    else:
        return False

def train():
        from ultralytics import YOLO

        # Load a YOLOv8 model (use 'yolov8n', 'yolov8s', etc. based on your preference)
        model = YOLO('yolov8n.pt')  # start from a pretrained model

        # Train the model using your custom dataset
        model.train(
            data='../Dataset/data.yaml',        # path to your YAML file
            epochs=20,               # change as needed
            imgsz=640,               # input image size
            batch=8,                 # batch size (adjust based on your GPU)
            name='fracture_model'    # folder name where results will be saved
        )

        from sklearn.metrics import confusion_matrix, precision_score, recall_score
        import numpy as np

        # Define class names (must match your dataset.yaml)
        class_names = ['elbow positive', 'fingers positive', 'forearm fracture', 
                       'humerus fracture', 'shoulder fracture', 'wrist positive']

        # Load the trained model
        model = YOLO('runs/detect/train3/weights/best.pt')

        # Run predictions on validation set or a test set
        results = model.predict(source='../Dataset/valid', save=False, stream=True)

        # Ground truths and predictions
        true_labels = []
        pred_labels = []

        for r in results:
            # Assuming one label per image for simplicity (YOLO is object detection, but modify as needed)
            boxes = r.boxes
            if boxes is not None and len(boxes.cls) > 0:
                pred = int(boxes.cls[0].item())   # top prediction
                pred_labels.append(pred)

                # Assuming ground truth labels are stored in r.path (customize this part to load your actual labels)
                true = int(r.path.split('_')[-1].split('.')[0])  # e.g., file name like image_2.jpg means class 2
                true_labels.append(true)

        # Compute confusion matrix
        cm = confusion_matrix(true_labels, pred_labels)

        # Plot confusion matrix
        plt.figure(figsize=(10, 8))
        sns.heatmap(cm, annot=True, fmt='d', xticklabels=class_names, yticklabels=class_names, cmap='Blues')
        plt.xlabel('True')
        plt.ylabel('Predicted')
        plt.title('Confusion Matrix')
        plt.tight_layout()
        plt.savefig('../Plots/confusion_matrix.png')

        # Calculate per-class precision and recall
        precision = precision_score(true_labels, pred_labels, average=None)
        recall = recall_score(true_labels, pred_labels, average=None)

        # Plot Precision and Recall
        plt.figure(figsize=(12, 6))
        x = np.arange(len(class_names))
        plt.plot(x, precision, label='Precision', marker='o', color='orange')
        plt.plot(x, recall, label='Recall', marker='s', color='orangered')
        plt.xticks(x, [name.title() for name in class_names], rotation=45)
        plt.ylim(0, 1.05)
        plt.xlabel('Class')
        plt.ylabel('Score')
        plt.title('Precision and Recall per Class')
        plt.legend()
        plt.grid(True)
        plt.tight_layout()
        plt.savefig('../Plots/precision_recall.png')


        




 
def md5(input_string):
    md5_hash = hashlib.md5()
    md5_hash.update(input_string.encode('utf-8'))
    return md5_hash.hexdigest()
def key_validate(str):
    conn = mssql.connect(
        user='root', password='root', host='localhost', database='intrusion'
        )
    cur = conn.cursor()
    private_key = extract_command_result("SerialNumber",getMachine_addr()) + extract_command_result("UUID",getUUID_addr())
    if private_key in str:
        cur.execute("select * from SOFTKEY where private_key = %s and public_key = %s",(md5(private_key),md5(extract_command_result(private_key,str))))
        data=cur.fetchone()
        if data:
            return True
        else:
            return False
    else:
        return False
