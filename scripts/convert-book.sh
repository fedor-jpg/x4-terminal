#!/bin/bash
# Convert any ebook to EPUB and upload to X4
# Usage: ./convert-book.sh /path/to/book.azw3
#        ./convert-book.sh /path/to/book.fb2
#        ./convert-book.sh /path/to/book.pdf

X4_IP="${X4_IP:-crosspoint.local}"
CONVERT="/opt/homebrew/bin/ebook-convert"
FILE="$1"

if [ -z "$FILE" ]; then
    echo 'Usage: convert-book.sh <file.azw3|.fb2|.mobi|.pdf|.txt>'
    exit 1
fi

if [ ! -f "$FILE" ]; then
    echo "File not found: $FILE"
    exit 1
fi

NAME=$(basename "$FILE" | sed 's/\.[^.]*$//')
EPUB="/tmp/${NAME}.epub"

echo "Converting $FILE → EPUB..."
$CONVERT "$FILE" "$EPUB" 2>&1 | tail -3

if [ ! -f "$EPUB" ]; then
    echo "Conversion failed"
    exit 1
fi

echo "Uploading to X4..."
curl -s -X POST "http://$X4_IP/upload"     -F "file=@$EPUB;filename=${NAME}.epub"     -F "path=/"     -w "\nHTTP %{http_code}\n"

echo "Done! Open ${NAME}.epub on X4."
