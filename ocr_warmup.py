import easyocr
print("Downloading EasyOCR models (en)... this might take a minute.")
reader = easyocr.Reader(['en'], gpu=False)
print("Models downloaded successfully.")
