#!/bin/bash
# Upload a book (EPUB/TXT) to X4 via CrossPoint's web interface
# Usage: ./upload-book.sh /path/to/book.epub

X4_IP="${X4_IP:-crosspoint.local}"
FILE="$1"

if [ -z "$FILE" ]; then
    echo "Usage: $0 <file.epub>"
    echo "Upload an EPUB or TXT file to your X4 e-reader"
    exit 1
fi

if [ ! -f "$FILE" ]; then
    echo "Error: File not found: $FILE"
    exit 1
fi

FILENAME=$(basename "$FILE")
echo "Uploading '$FILENAME' to X4 at $X4_IP..."

curl -s -X POST "http://$X4_IP/upload" \
    -F "file=@$FILE;filename=$FILENAME" \
    -F "path=/" \
    -w "\nHTTP %{http_code}\n"

if [ $? -eq 0 ]; then
    echo "Done! Open the book on your X4."
else
    echo "Error: Could not connect to X4. Is it on WiFi?"
fi
