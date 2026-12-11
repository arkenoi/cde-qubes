#!/usr/bin/python3
"""A CDE icon theme for Claws Mail, built from the NsCDE icon theme.

Claws Mail follows the GTK theme (cdetheme) for its widgets, but its toolbar, folder-tree,
message-list and MIME icons are its own "pixmap theme": a flat directory with one file per
stock pixmap name (mail_compose.png, inbox_close.png, ...). Claws looks up <name>.png, then
.xpm, then .svg in the theme directory, and falls back to its built-in XPM for any name that
is missing, so a theme may be partial. PNG and XPM are shown at their own pixel size and
never scaled, and the message-list columns are only 10-13 px wide, so every file here is
written at exactly the size of the built-in XPM it replaces (toolbar 24x24, folder tree
16x16, list columns 12x12, ...; see SIZES).

The artwork is NsCDE's, unchanged where NsCDE draws the icon at the size Claws needs.
Otherwise it is resized without blur:
  * an icon whose drawn content (alpha bounding box) fits the slot is cropped and centred,
    with no resampling at all;
  * the small slots NsCDE has no size for (10-15 px list, status and viewer icons) start
    from NsCDE's 16 px art, which is drawn for small sizes and reads better at 12 px than
    a halved 24 px icon; it is brought down by an area average (the "smooth down" step of
    sharp bilinear: nearest neighbour up to a whole multiple of the slot, then area down);
  * an icon from a size that is a whole multiple of the slot (24 -> 12 for badges, the
    status-bar network icons and the two-person address icons) is reduced by averaging
    whole pixel blocks;
  * bigger slots (the 96 px contact placeholder, the 128 px compose window icon) are whole-
    number nearest-neighbour enlargements of the 48 and 32 px art.
No icon is a plain bilinear shrink of a much larger one.
Where NsCDE has no single icon for a state (a folder with marked messages, a signature that
failed), the file is a base NsCDE icon with a second NsCDE icon reduced to a small badge in
one corner. Nothing else is drawn. Names NsCDE has nothing for are left out (Claws keeps
its own icon); the run prints them.

  claws_theme.py NSCDE_DIR OUTDIR
writes OUTDIR/CDE/ (the PNGs, .claws_themeinfo, README, COPYING: NSCDE_DIR's notice plus the
GPL-3.0 text from NSCDE_DIR/../../LICENSE, i.e. the panel repository's). Install it as
/usr/share/claws-mail/themes/CDE or ~/.claws-mail/themes/CDE (Claws lists themes only from
there) and select it in Configuration > Preferences > Display > Themes (clawsrc:
pixmap_theme_path=<exactly that dir>).
Then claws_toolbar_art.py OUTDIR/CDE replaces the 24x24 toolbar icons with its own
drawings (the Solaris CDE Mailer look); the README written here says so.
Deterministic: same inputs, same pixels (byte-identical with the same Pillow/zlib).
Needs only PIL.
SPDX-License-Identifier: MIT (this script; the icons it writes are NsCDE's, GPL-3.0)
"""
import hashlib
import os
import shutil
import sys

from PIL import Image

THEME = 'CDE'
NSCDE_SIZES = (16, 22, 24, 32, 48)

# Every Claws Mail stock pixmap name (src/stock_pixmap.c pixmaps[], identical in 4.1.1 to
# 4.4.0) with the width x height of its built-in XPM, which is the size the UI is laid out
# for. The four application icons/logos are not in the list: Claws never looks them up in a
# theme.
SIZES = {
    'addr_one': (16, 13), 'addr_two': (16, 13), 'address': (16, 16),
    'address_book': (24, 24), 'address_search': (16, 16), 'anonymous': (96, 96),
    'book': (16, 16), 'category': (16, 16), 'checkbox_off': (13, 13), 'checkbox_on': (13, 13),
    'check_spelling': (24, 24), 'clip': (12, 12), 'clipkey': (12, 12),
    'clip_gpg_signed': (12, 12), 'close': (24, 24), 'complete': (16, 16),
    'continue': (13, 13), 'deleted': (12, 12),
    'dir_close': (16, 16), 'dir_close_hrm': (16, 16), 'dir_open': (16, 16),
    'dir_open_hrm': (16, 16), 'dir_close_mark': (16, 16), 'dir_close_hrm_mark': (16, 16),
    'dir_open_mark': (16, 16), 'dir_open_hrm_mark': (16, 16),
    'down_arrow': (24, 24), 'up_arrow': (24, 24), 'edit_extern': (24, 24),
    'error': (10, 10), 'exec': (24, 24), 'forwarded': (12, 12), 'group': (16, 16),
    'ignorethread': (12, 12),
    'inbox_close': (16, 16), 'inbox_close_hrm': (16, 16), 'inbox_open': (16, 16),
    'inbox_open_hrm': (16, 16), 'inbox_close_mark': (16, 16),
    'inbox_close_hrm_mark': (16, 16), 'inbox_open_mark': (16, 16),
    'inbox_open_hrm_mark': (16, 16),
    'insert_file': (24, 24), 'interface': (16, 16), 'jpilot': (16, 16), 'key': (12, 12),
    'key_gpg_signed': (12, 12), 'ldap': (16, 16), 'linewrapcurrent': (24, 24),
    'linewrap': (24, 24), 'locked': (12, 12), 'mail_draft': (24, 24),
    'mail_attach': (24, 24), 'mail_compose': (24, 24), 'mail_forward': (24, 24),
    'mail_privacy_encrypted': (24, 24), 'mail_privacy_signed': (24, 24),
    'mail_receive': (24, 24), 'mail_receive_all': (24, 24), 'mail_reply': (24, 24),
    'mail_reply_to_all': (24, 24), 'mail_reply_to_author': (24, 24),
    'mail_reply_to_list': (24, 24), 'mail_send': (24, 24), 'mail_send_queue': (24, 24),
    'mail_sign': (24, 24), 'open_mail': (24, 24), 'mark': (12, 12), 'new': (15, 12),
    'news_compose': (24, 24),
    'outbox_close': (16, 16), 'outbox_close_hrm': (16, 16), 'outbox_open': (16, 16),
    'outbox_open_hrm': (16, 16), 'outbox_close_mark': (16, 16),
    'outbox_close_hrm_mark': (16, 16), 'outbox_open_mark': (16, 16),
    'outbox_open_hrm_mark': (16, 16),
    'replied': (12, 12), 'replied_and_forwarded': (12, 12), 'paste': (24, 24),
    'preferences': (24, 24), 'properties': (24, 24),
    'queue_close': (16, 16), 'queue_close_hrm': (16, 16), 'queue_open': (16, 16),
    'queue_open_hrm': (16, 16),
    'trash_open': (16, 16), 'trash_open_hrm': (16, 16), 'trash_close': (16, 16),
    'trash_close_hrm': (16, 16),
    'queue_close_mark': (16, 16), 'queue_close_hrm_mark': (16, 16),
    'queue_open_mark': (16, 16), 'queue_open_hrm_mark': (16, 16),
    'trash_open_mark': (16, 16), 'trash_open_hrm_mark': (16, 16),
    'trash_close_mark': (16, 16), 'trash_close_hrm_mark': (16, 16),
    'unread': (15, 12), 'vcard': (16, 16), 'online': (26, 12), 'offline': (26, 12),
    'notice_warn': (24, 24), 'notice_error': (24, 24), 'notice_note': (24, 24),
    'quicksearch': (12, 12), 'gpg_signed': (12, 12), 'go_folders': (24, 24),
    'drafts_close': (16, 16), 'drafts_open': (16, 16), 'drafts_close_mark': (16, 16),
    'drafts_open_mark': (16, 16),
    'mime_text_plain': (16, 16), 'mime_text_html': (16, 16), 'mime_text_patch': (16, 16),
    'mime_application': (16, 16), 'mime_image': (16, 16), 'mime_audio': (16, 16),
    'mime_text_enriched': (16, 16), 'mime_unknown': (16, 16), 'mime_pdf': (16, 16),
    'mime_ps': (16, 16), 'mime_calendar': (16, 16), 'mime_pgpsig': (16, 16),
    'printer_btn': (24, 24), 'printer': (16, 16),
    'privacy_signed': (24, 24), 'privacy_passed': (24, 24), 'privacy_failed': (24, 24),
    'privacy_unknown': (24, 24), 'privacy_expired': (24, 24), 'privacy_warn': (24, 24),
    'privacy_emblem_encrypted': (9, 11), 'privacy_emblem_signed': (15, 16),
    'privacy_emblem_passed': (15, 16), 'privacy_emblem_failed': (15, 16),
    'privacy_emblem_warn': (15, 16),
    'mime_message': (16, 16), 'read': (15, 12), 'delete_btn': (24, 24),
    'delete_dup_btn': (24, 24), 'cancel': (24, 24), 'trash_btn': (24, 24),
    'claws_mail_compose_logo': (128, 128),
    'dir_noselect_close': (16, 16), 'dir_noselect_close_mark': (16, 16),
    'dir_noselect_open': (16, 16), 'dir_subs_close_mark': (16, 16),
    'dir_subs_close': (16, 16), 'dir_subs_open': (16, 16),
    'spam': (12, 12), 'spam_btn': (24, 24), 'ham_btn': (24, 24), 'moved': (12, 12),
    'copied': (12, 12), 'selection': (12, 12), 'watchthread': (12, 12),
    'tray_newmail_offline': (16, 16), 'tray_newmail': (16, 16),
    'tray_newmarkedmail_offline': (16, 16), 'tray_newmarkedmail': (16, 16),
    'tray_nomail_offline': (16, 16), 'tray_nomail': (16, 16),
    'tray_unreadmail_offline': (16, 16), 'tray_unreadmail': (16, 16),
    'tray_unreadmarkedmail_offline': (16, 16), 'tray_unreadmarkedmail': (16, 16),
    'doc_index': (14, 14), 'doc_index_close': (14, 14), 'doc_info': (14, 14),
    'first_arrow': (16, 16), 'last_arrow': (16, 16), 'left_arrow': (16, 16),
    'right_arrow': (16, 16), 'rotate_left': (16, 16), 'rotate_right': (16, 16),
    'zoom_fit': (14, 14), 'zoom_in': (14, 14), 'zoom_out': (14, 14), 'zoom_width': (14, 14),
    'mark_ignorethread': (24, 24), 'mark_watchthread': (24, 24), 'mark_mark': (24, 24),
    'mark_unmark': (24, 24), 'mark_locked': (24, 24), 'mark_unlocked': (24, 24),
    'mark_allread': (24, 24), 'mark_allunread': (24, 24), 'mark_read': (24, 24),
    'mark_unread': (24, 24), 'empty': (1, 1),
}

# ------------------------------------------------------------------ the mapping
# Claws name -> (source, reason). A source is an NsCDE icon as "context/name"; "@N" picks the
# NsCDE size to start from (default: the slot's own size if NsCDE has it, else the best one,
# see pick_size). "A + B" puts B as a badge on A; the badge is "context/name@N:corner:px",
# i.e. NsCDE size N fitted into a px-square box at corner tl/tr/bl/br. Reasons are given
# where the choice is not just the freedesktop name for the same thing. None = not mapped.
MARK = 'emblems/emblem-default@16:br:8'      # green tick disc: "contains marked messages"
HRM = 'actions/process-stop@24:bl:8'         # red stop disc: "read messages hidden"
#   (Claws' own icons turn such a folder red; NsCDE's grey crossed box was unreadable at 8 px)


def _folders(prefix, close, open_, open_close_reason=''):
    """The 8 states of one folder type: close/open x plain/hrm x plain/mark."""
    out = {}
    for state, base in (('close', close), ('open', open_)):
        out[f'{prefix}_{state}'] = (base, open_close_reason)
        out[f'{prefix}_{state}_hrm'] = (f'{base} + {HRM}', 'red stop badge = read messages hidden')
        out[f'{prefix}_{state}_mark'] = (f'{base} + {MARK}', 'tick badge = has marked messages')
        out[f'{prefix}_{state}_hrm_mark'] = (f'{base} + {HRM} + {MARK}', 'both badges')
    return out


MAP = {
    # --- address book
    'addr_one': ('status/avatar-default@24', 'one person; the 24 px art halved fits the 16x13 row'),
    'addr_two': ('apps/system-users@24', 'two people = a group address'),
    'address': ('mimetypes/x-office-contact', 'contact card'),
    'address_book': ('mimetypes/x-office-address-book', ''),
    'address_search': ('actions/system-search', 'magnifier'),
    'anonymous': ('status/avatar-default@48', 'placeholder portrait, 48 px doubled'),
    'book': ('mimetypes/x-office-address-book', ''),
    'category': ('places/folder', 'a category is a folder inside a book'),
    'group': ('apps/system-users', ''),
    'interface': ('devices/computer', 'an address-book back end (a source type), not a book'),
    'jpilot': ('devices/pda', 'JPilot = Palm PDA'),
    'ldap': ('places/network-server', 'directory server'),
    'vcard': ('actions/stock_new-bcard', 'card file (NsCDE vcard is the address-book picture)'),
    # --- About dialog feature list: NsCDE has no check-box glyphs
    'checkbox_off': (None, 'NsCDE has no check-box icon; About dialog only'),
    'checkbox_on': (None, 'NsCDE has no check-box icon; About dialog only'),
    # --- main / compose / message-view toolbars (24x24, NsCDE draws all at 24)
    'check_spelling': ('actions/tools-check-spelling', ''),
    'close': ('actions/window-close', ''),
    'down_arrow': ('actions/go-down', 'next message'),
    'up_arrow': ('actions/go-up', 'previous message'),
    'edit_extern': ('apps/accessories-text-editor', 'external editor'),
    'exec': ('actions/system-run', 'execute pending moves/deletions'),
    'insert_file': ('actions/insert-text', 'insert a file into the body text'),
    'linewrapcurrent': ('actions/format-justify-left', 'wrap one paragraph: ragged lines'),
    'linewrap': ('actions/format-justify-fill', 'wrap all: full block of lines'),
    'mail_draft': ('actions/document-save', 'save as draft'),
    'mail_attach': ('status/mail-attachment', ''),
    'mail_compose': ('actions/mail-message-new', ''),
    'mail_forward': ('actions/mail-forward', ''),
    'mail_privacy_encrypted': ('mimetypes/application-pgp-encrypted', 'encrypt toggle'),
    'mail_privacy_signed': ('status/mail-signed', 'sign toggle'),
    'mail_receive': ('actions/mail-receive', ''),
    'mail_receive_all': ('actions/mail-receive', 'Get Mail: the tray with arrows, as Receive'),
    'mail_reply': ('status/mail-replied', 'plain reply: envelope with reply arrow'),
    'mail_reply_to_all': ('actions/mail-reply-all', ''),
    'mail_reply_to_author': ('actions/mail-reply-sender', ''),
    'mail_reply_to_list': ('actions/mail-reply-all + actions/view-list-text@16:br:10', 'reply all + list'),
    'mail_send': ('actions/mail-send', ''),
    'mail_send_queue': ('places/mail-folder-outbox', 'send the outbox queue / send later'),
    'mail_sign': ('mimetypes/x-office-document', 'insert signature: page with a pen stroke'),
    'open_mail': ('status/mail-read', 'opened envelope'),
    'news_compose': ('actions/view-pim-news', ''),
    'paste': ('actions/edit-paste', ''),
    'preferences': ('categories/preferences-system', ''),
    'properties': ('actions/document-properties', ''),
    'go_folders': ('actions/view-sidetree', 'window with the side tree = show folder list'),
    'printer_btn': ('actions/document-print', ''),
    'delete_btn': ('actions/edit-clear', 'delete for good = the X key; the bin is Trash'),
    'delete_dup_btn': ('actions/edit-copy + actions/process-stop@24:br:12',
                       'duplicate pages with a stop badge'),
    'cancel': ('actions/process-stop', ''),
    'trash_btn': ('places/user-trash', ''),
    'spam_btn': ('actions/mail-mark-junk', ''),
    'ham_btn': ('actions/mail-mark-notjunk', ''),
    'mark_ignorethread': ('mimetypes/message + actions/process-stop@24:br:12', 'muted thread'),
    'mark_watchthread': ('mimetypes/message + actions/system-search@24:br:12', 'watched thread'),
    'mark_mark': ('mimetypes/message + emblems/emblem-default@24:br:12', 'the same green tick as a marked message'),
    'mark_unmark': ('mimetypes/message + emblems/emblem-unreadable@24:br:12', ''),
    'mark_locked': ('actions/object-locked', ''),
    'mark_unlocked': ('actions/object-unlocked', ''),
    'mark_allread': ('actions/mail-mark-read + actions/dnd-multiple@24:br:12',
                     'mark-read with a many-pages badge'),
    'mark_allunread': ('actions/mail-mark-unread + actions/dnd-multiple@24:br:12',
                       'mark-unread with a many-pages badge'),
    'mark_read': ('actions/mail-mark-read', ''),
    'mark_unread': ('actions/mail-mark-unread', ''),
    # --- receive dialog, notices, status bar
    'complete': ('actions/dialog-ok-apply', 'green tick'),
    'continue': ('emblems/emblem-urgent', 'clock = in progress'),
    'error': ('status/dialog-error', ''),
    'notice_warn': ('status/dialog-warning', ''),
    'notice_error': ('status/dialog-error', ''),
    'notice_note': ('status/dialog-information', ''),
    'online': ('status/network-idle@24 + emblems/emblem-default@16:br:8',
               'connected computers; at 12 px online and offline differ only by the badge'),
    'offline': ('status/network-offline@24 + actions/process-stop@24:br:8', ''),
    # --- message list columns (12x12; new/unread/read 15x12)
    'new': ('status/mail-unread', 'envelope with the "new" spark'),
    'unread': ('mimetypes/message', 'closed plain envelope: seen in the list, not read'),
    'read': ('status/mail-read', 'opened envelope'),
    'replied': ('status/mail-replied', ''),
    'forwarded': ('actions/mail-forward', ''),
    'replied_and_forwarded': ('status/mail-replied + actions/mail-forward@16:br:8',
                              'reply icon with a forward badge'),
    'ignorethread': ('actions/process-stop', 'stop sign = muted thread'),
    'watchthread': ('actions/system-search', 'magnifier = watched thread'),
    'spam': ('actions/mail-mark-junk', ''),
    'mark': ('actions/dialog-ok-apply', 'Claws shows "marked" as a tick'),
    'deleted': ('actions/edit-delete', ''),
    'moved': ('actions/go-jump', 'arrow = to be moved'),
    'copied': ('actions/edit-copy', ''),
    'locked': ('actions/object-locked', ''),
    'clip': (None, 'NsCDE has no paperclip that reads at 12 px; Claws keeps its own black clip'),
    'key': ('apps/kgpg', 'encrypted = gold padlock; the grey padlock is "locked"'),
    'gpg_signed': ('mimetypes/stock_certificate', 'certificate with a seal: the signed page is unreadable at 12 px'),
    'clipkey': (None, 'NsCDE has no paperclip that reads at 12 px; Claws keeps its own black clip'),
    'clip_gpg_signed': (None, 'NsCDE has no paperclip that reads at 12 px; Claws keeps its own black clip'),
    'key_gpg_signed': ('apps/kgpg + mimetypes/stock_certificate@16:br:8', 'encrypted + signed'),
    'quicksearch': ('actions/system-search', ''),
    'selection': ('actions/edit-select-all', 'multi-select toggle (handheld builds only)'),
    # --- MIME parts
    'mime_text_plain': ('mimetypes/text-plain', ''),
    'mime_text_html': ('mimetypes/text-html', ''),
    'mime_text_patch': ('mimetypes/text-x-patch', ''),
    'mime_application': ('mimetypes/binary', 'application data: the binary page'),
    'mime_image': ('mimetypes/image-x-generic', ''),
    'mime_audio': ('mimetypes/audio-x-generic', ''),
    'mime_text_enriched': ('mimetypes/text-rtf', 'rich text'),
    'mime_unknown': ('mimetypes/application-octet-stream', 'page with a question mark'),
    'mime_pdf': ('mimetypes/application-pdf', ''),
    'mime_ps': ('mimetypes/application-postscript', ''),
    'mime_calendar': ('mimetypes/text-calendar', ''),
    'mime_pgpsig': ('mimetypes/stock_certificate', 'signature part'),
    'mime_message': ('mimetypes/message-rfc822', ''),
    'printer': ('actions/document-print', ''),
    # --- signature status (message view) and the emblems put on MIME icons
    'privacy_signed': ('status/mail-signed', 'signed, not yet checked'),
    'privacy_passed': ('status/mail-signed-verified', ''),
    'privacy_failed': ('status/mail-signed + status/dialog-error@24:br:12', ''),
    'privacy_unknown': ('status/mail-signed + status/dialog-question@24:br:12', 'no key'),
    'privacy_expired': ('status/mail-signed + emblems/emblem-urgent@24:br:12', 'red clock = expired'),
    'privacy_warn': ('status/mail-signed + status/dialog-warning@24:br:12', ''),
    'privacy_emblem_encrypted': ('apps/kgpg', 'gold padlock, as the encrypted column'),
    'privacy_emblem_signed': ('mimetypes/stock_certificate', ''),
    'privacy_emblem_passed': ('mimetypes/stock_certificate + emblems/emblem-default@16:br:8', 'signature good'),
    'privacy_emblem_failed': ('mimetypes/stock_certificate + status/dialog-error@16:br:8', ''),
    'privacy_emblem_warn': ('mimetypes/stock_certificate + status/dialog-warning@16:br:8', ''),
    'claws_mail_compose_logo': ('actions/mail-message-new@48', 'compose window icon, 48 px x2 in a 128 box'),
    # --- notification plugin tray icons
    'tray_nomail': ('status/mail-read', 'opened envelope = nothing waiting'),
    'tray_unreadmail': ('mimetypes/message', ''),
    'tray_newmail': ('status/mail-unread', ''),
    'tray_unreadmarkedmail': (f'mimetypes/message + {MARK}', ''),
    'tray_newmarkedmail': (f'status/mail-unread + {MARK}', ''),
    'tray_nomail_offline': ('status/mail-read + actions/process-stop@16:bl:8', 'stop badge = offline'),
    'tray_unreadmail_offline': ('mimetypes/message + actions/process-stop@16:bl:8', ''),
    'tray_newmail_offline': ('status/mail-unread + actions/process-stop@16:bl:8', ''),
    'tray_unreadmarkedmail_offline': (f'mimetypes/message + actions/process-stop@16:bl:8 + {MARK}', ''),
    'tray_newmarkedmail_offline': (f'status/mail-unread + actions/process-stop@16:bl:8 + {MARK}', ''),
    # --- PDF viewer / fancy viewer plugins
    'doc_index': ('actions/view-list-tree', 'outline'),
    'doc_index_close': ('actions/window-close', ''),
    'doc_info': ('status/dialog-information', ''),
    'first_arrow': ('actions/go-first', ''),
    'last_arrow': ('actions/go-last', ''),
    'left_arrow': ('actions/go-previous', ''),
    'right_arrow': ('actions/go-next', ''),
    'rotate_left': ('actions/object-rotate-left', ''),
    'rotate_right': ('actions/object-rotate-right', ''),
    'zoom_fit': ('actions/zoom-fit-best', ''),
    'zoom_in': ('actions/zoom-in', ''),
    'zoom_out': ('actions/zoom-out', ''),
    'zoom_width': ('actions/zoom-original', '1:1'),
    'empty': (None, 'a 1x1 transparent spacer; the built-in one is already that'),
}
# folder tree: 8 states per folder type (close/open, +read hidden, +marked)
MAP.update(_folders('dir', 'places/folder', 'status/folder-open'))
MAP.update(_folders('inbox', 'places/mail-folder-inbox', 'places/mail-folder-inbox',
                    'NsCDE has one inbox tray for both states'))
MAP.update(_folders('outbox', 'places/mail-folder-outbox', 'places/mail-folder-outbox',
                    'Claws "outbox" is the Sent folder: the out-tray (NsCDE mail-folder-sent '
                    'is a bare 14x7 envelope that does not read as a folder)'))
MAP.update(_folders('queue', 'places/folder + emblems/emblem-urgent@16:tr:8',
                    'status/folder-open + emblems/emblem-urgent@16:tr:8',
                    'mail waiting to go out: a folder with a clock, as Claws draws it'))
MAP.update(_folders('trash', 'places/user-trash', 'places/user-trash',
                    'one bin for both states'))
for st in ('close', 'open'):
    MAP[f'drafts_{st}'] = ('places/folder-documents', 'folder of unfinished documents')
    MAP[f'drafts_{st}_mark'] = (f'places/folder-documents + {MARK}', '')
MAP['dir_noselect_close'] = ('places/folder', 'IMAP folder that only holds folders; NsCDE '
                             'has no greyed-out folder, so it looks like an ordinary one')
MAP['dir_noselect_close_mark'] = (f'places/folder + {MARK}', '')
MAP['dir_noselect_open'] = ('status/folder-open', '')
MAP['dir_subs_close'] = ('places/folder-saved-search', 'subscribed-folders-only view = a filter')
MAP['dir_subs_close_mark'] = (f'places/folder-saved-search + {MARK}', '')
MAP['dir_subs_open'] = ('places/folder-saved-search', '')


# ------------------------------------------------------------------ resizing
def alpha_bbox(im):
    return im.getchannel('A').point(lambda v: 255 if v else 0).getbbox()


def resize_sharp(im, w, h):
    """Resize without blur where possible: whole-pixel-block averaging for whole-number
    reductions, nearest neighbour for whole-number enlargements, else nearest neighbour up to
    the next whole multiple and an area average down. Works on premultiplied alpha so that
    transparent pixels do not darken the edges."""
    if (w, h) == im.size:
        return im
    sw, sh = im.size
    pm = im.convert('RGBa')
    if sw % w == 0 and sh % h == 0 and sw // w == sh // h:
        out = pm.reduce(sw // w)
    elif w % sw == 0 and h % sh == 0 and w // sw == h // sh:
        out = pm.resize((w, h), Image.NEAREST)
    else:
        k = max(1, -(-w // sw), -(-h // sh))
        out = pm.resize((sw * k, sh * k), Image.NEAREST).resize((w, h), Image.BOX)
    return out.convert('RGBA')


def fit(im, w, h):
    """Put an icon into a w x h transparent canvas: as is when it is that size; enlarged by a
    whole number (nearest neighbour) when the slot is at least twice its size, else centred
    when it is smaller; its drawn part cropped and centred when that fits; reduced by a whole
    number when the slot divides it; else scaled sharp. Aspect is always kept."""
    if im.size == (w, h):
        return im
    canvas = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    if im.width <= w and im.height <= h:
        k = min(w // im.width, h // im.height)
        if k >= 2:
            im = im.resize((im.width * k, im.height * k), Image.NEAREST)
        canvas.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
        return canvas
    bb = alpha_bbox(im)
    part = im.crop(bb) if bb else im
    if part.width > w or part.height > h:
        for n in sorted({w, h}, reverse=True):
            if im.width == im.height and im.width % n == 0:
                small = resize_sharp(im, n, n)
                bb2 = alpha_bbox(small)
                if bb2 and bb2[2] - bb2[0] <= w and bb2[3] - bb2[1] <= h:
                    return fit(small.crop(bb2), w, h)
        f = min(w / part.width, h / part.height)
        part = resize_sharp(part, max(1, round(part.width * f)), max(1, round(part.height * f)))
    canvas.paste(part, ((w - part.width) // 2, (h - part.height) // 2))
    return canvas


# ------------------------------------------------------------------ loading
class NsCDE:
    def __init__(self, root):
        self.root = root
        self.cache = {}

    def path(self, ref, size):
        return os.path.join(self.root, f'{size}x{size}', ref + '.png')

    def has(self, ref, size):
        return os.path.isfile(self.path(ref, size))

    def load(self, ref, size):
        key = (ref, size)
        if key not in self.cache:
            p = self.path(ref, size)
            im = Image.open(p)
            im.load()
            if im.size != (size, size):
                raise SystemExit(f'{p}: is {im.size}, not {size}x{size}')
            im = im.convert('RGBA')
            self.cache[key] = im
        return self.cache[key]

    def pick_size(self, ref, w, h):
        """The NsCDE size to start from for a w x h slot: the slot's own size; else the
        smallest size whose drawn part fits the slot uncut; else the next size up if it is
        less than twice the slot (NsCDE draws its 16 px icons for small sizes, and a 16 px
        icon brought to 12 reads better than a 24 px one halved); else a whole multiple of the
        slot; else the smallest size larger than it; else the largest there is."""
        n = max(w, h)
        have = [s for s in NSCDE_SIZES if self.has(ref, s)]
        if not have:
            raise SystemExit(f'NsCDE has no {ref}')
        if n in have:
            return n
        for s in have:
            bb = alpha_bbox(self.load(ref, s))
            if bb and bb[2] - bb[0] <= w and bb[3] - bb[1] <= h:
                return s
        for s in have:
            if n < s < 2 * n:
                return s
        for s in have:
            if s % n == 0:
                return s
        bigger = [s for s in have if s > n]
        return bigger[0] if bigger else have[-1]


def parse_ref(text):
    """"context/name[@size][:corner:px]" -> (ref, size or None, corner or None, px or None)"""
    corner = px = None
    if ':' in text:
        text, corner, px = text.split(':')
        px = int(px)
    size = None
    if '@' in text:
        text, size = text.split('@')
        size = int(size)
    return text, size, corner, px


def render(lib, spec, w, h):
    parts = [p.strip() for p in spec.split('+')]
    ref, size, _, _ = parse_ref(parts[0])
    size = size or lib.pick_size(ref, w, h)
    im = fit(lib.load(ref, size), w, h)
    for badge in parts[1:]:
        bref, bsize, corner, px = parse_ref(badge)
        bsize = bsize or lib.pick_size(bref, px, px)
        b = fit(lib.load(bref, bsize), px, px)
        bb = alpha_bbox(b) or (0, 0, px, px)
        b = b.crop(bb)
        x = 0 if corner[1] == 'l' else w - b.width
        y = 0 if corner[0] == 't' else h - b.height
        layer = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        layer.paste(b, (x, y))
        im = Image.alpha_composite(im, layer)
    return im


def build(nscde_dir, outdir):
    lib = NsCDE(nscde_dir)
    unknown = set(MAP) - set(SIZES)
    if unknown:
        raise SystemExit(f'not Claws pixmap names: {sorted(unknown)}')
    missing = set(SIZES) - set(MAP)
    if missing:
        raise SystemExit(f'no mapping decision for: {sorted(missing)}')
    theme = os.path.join(outdir, THEME)
    if os.path.isdir(theme):
        shutil.rmtree(theme)
    os.makedirs(theme)
    written, unmapped, digests = {}, {}, {}
    for name in sorted(SIZES):
        spec, reason = MAP[name]
        if spec is None:
            unmapped[name] = reason
            continue
        w, h = SIZES[name]
        im = render(lib, spec, w, h)
        assert im.size == (w, h) and im.mode == 'RGBA', name
        path = os.path.join(theme, name + '.png')
        im.save(path, optimize=False)
        written[name] = spec
        digests.setdefault(hashlib.sha256(im.tobytes()).hexdigest(), []).append(name)
    with open(os.path.join(theme, '.claws_themeinfo'), 'w') as f:
        f.write('CDE\nNsCDE artwork; toolbar: cde-qubes\nhttps://github.com/NsCDE/NsCDE\n')
    # GPL-3.0 wants the licence text itself with (modified) copies: NsCDE's notice, then the
    # full text from the panel repository the NsCDE icons come with (its LICENSE, GPL-3.0)
    gpl = os.path.join(nscde_dir, os.pardir, os.pardir, 'LICENSE')
    with open(gpl) as f:
        text = f.read()
    if 'GNU GENERAL PUBLIC LICENSE' not in text or 'Version 3' not in text:
        raise SystemExit(gpl + ': not the GPL-3.0 text')
    with open(os.path.join(nscde_dir, 'COPYING')) as f:
        notice = f.read()
    with open(os.path.join(theme, 'COPYING'), 'w') as f:
        f.write(notice.rstrip('\n') + '\n\n' + '=' * 72 + '\n\n' + text)
    with open(os.path.join(theme, 'README'), 'w') as f:
        f.write(README.format(n=len(written), unmapped=', '.join(sorted(unmapped))))
    return written, unmapped, [v for v in digests.values() if len(v) > 1]


README = """CDE pixmap theme for Claws Mail
===============================

{n} toolbar, folder, message-list and MIME icons for Claws Mail, so that Claws matches
a CDE/Motif desktop.

The 24x24 toolbar icons are original drawings in the manner of the Solaris CDE Mailer
(dtmail) toolbar, made pixel by pixel by claws_toolbar_art.py (cde-qubes, MIT; nothing
in them is copied from Sun's or anyone's artwork). Every other icon is from the NsCDE
icon theme (https://github.com/NsCDE/NsCDE), NsCDE's artwork, licensed GPL-3.0-only,
see COPYING. Some of those put a second NsCDE icon as a small badge on a first one
(e.g. a folder with marked messages).

Generated by claws_theme.py, then claws_toolbar_art.py (cde-qubes, MIT). Every file is a PNG at the exact pixel size
of the Claws built-in icon it replaces. Names not in this directory keep Claws' own
icons: {unmapped}.

Install: copy this directory to /usr/share/claws-mail/themes/CDE (all users) or
~/.claws-mail/themes/CDE; Claws lists themes only from those two places. Then choose
"CDE" in Configuration > Preferences > Display > Themes, or, with Claws not running, set
clawsrc [Common] pixmap_theme_path to exactly that directory (no trailing slash). In a
CDE-themed Qubes template: cde-theme-apply --claws.
"""


def main(argv):
    if len(argv) != 3:
        raise SystemExit(__doc__)
    written, unmapped, dups = build(argv[1], argv[2])
    print(f'{len(written)} icons written to {os.path.join(argv[2], THEME)}')
    for name, why in sorted(unmapped.items()):
        print(f'  unmapped {name}: {why}')
    for group in dups:
        print('  same picture:', ' '.join(sorted(group)))


if __name__ == '__main__':
    main(sys.argv)
