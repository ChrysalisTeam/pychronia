#!/bin/bash
# Launch from anywhere: runs from the root of the checkout. Set DJANGO_SETTINGS_MODULE (or use the ".env" files),
# and PYTHON to the virtualenv interpreter if "python" is not the right one.

cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
PYTHON=${PYTHON:-python}

res=0

echo -e "\n***CLEARING OLD DJANGO SESSIONS***\n"
$PYTHON manage.py clearsessions
res=$(($res + $?))


echo -e "\n***MAKING BACKUP OF PYCHRONIA GAMES***\n"
$PYTHON manage.py backup_all_games
res=$(($res + $?))

echo -e "\n***MAKING SANITY CHECK OF PYCHRONIA GAMES***\n"
$PYTHON manage.py check_global_sanity
res=$(($res + $?))

echo -e "\n***RESETTING DEMO OF PYCHRONIA GAME***\n"
$PYTHON manage.py reset_demo_account
res=$(($res + $?))

echo -e "\n***PACKING ZODB DATABASE***\n"
$PYTHON -m relstorage.zodbpack -d 2 "${ZODBPACK_CONF:-zodbpack.conf}"
res=$(($res + $?))


# NOT FOR NOW, TO BE ACTIVATED SOON #
#echo -e "\n***NOTIFYING NOVELTIES PYCHRONIA GAMES***\n"
#$PYTHON manage.py notify_novelties_by_email
#res=$(($res + $?))

exit $res


