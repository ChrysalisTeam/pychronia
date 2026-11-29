#!/bin/bash
# Launch from anywhere: runs from the root of the checkout. Set DJANGO_SETTINGS_MODULE (or use the ".env" files),
# and PYTHON to the virtualenv interpreter if "python" is not the right one.

cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
PYTHON=${PYTHON:-python}

res=0

echo -e "\n***CLEARING OLD DJANGO SESSIONS***\n"
$PYTHON manage.py clearsessions
res=$(($res + $?))

echo -e "\n***CLEARING OLD DJANGO THUMBNAILS***\n"
$PYTHON manage.py thumbnail_cleanup
res=$(($res + $?))

echo -e "\n***CLEARING OLD DJANGO REQUEST STATS***\n"
$PYTHON manage.py purgerequests --noinput 1 month
res=$(($res + $?))

exit $res