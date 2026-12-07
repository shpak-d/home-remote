// Explicit physical positions. Labels describe standard US / Ukrainian XKB layouts;
// selecting labels does not change the active Linux layout.
export const rows = [
 [['KEY_GRAVE','`',"'"],['KEY_1','1','1'],['KEY_2','2','2'],['KEY_3','3','3'],['KEY_4','4','4'],['KEY_5','5','5'],['KEY_6','6','6'],['KEY_7','7','7'],['KEY_8','8','8'],['KEY_9','9','9'],['KEY_0','0','0'],['KEY_MINUS','−','−'],['KEY_EQUAL','=','=' ],['KEY_BACKSPACE','⌫','⌫']],
 [['KEY_TAB','Tab','Tab'],['KEY_Q','q','й'],['KEY_W','w','ц'],['KEY_E','e','у'],['KEY_R','r','к'],['KEY_T','t','е'],['KEY_Y','y','н'],['KEY_U','u','г'],['KEY_I','i','ш'],['KEY_O','o','щ'],['KEY_P','p','з'],['KEY_LEFTBRACE','[','х'],['KEY_RIGHTBRACE',']','ї'],['KEY_BACKSLASH','\\','ґ']],
 [['KEY_CAPSLOCK','Caps','Caps'],['KEY_A','a','ф'],['KEY_S','s','і'],['KEY_D','d','в'],['KEY_F','f','а'],['KEY_G','g','п'],['KEY_H','h','р'],['KEY_J','j','о'],['KEY_K','k','л'],['KEY_L','l','д'],['KEY_SEMICOLON',';','ж'],['KEY_APOSTROPHE',"'",'є'],['KEY_ENTER','↵','↵']],
 [['KEY_LEFTSHIFT','Shift','Shift'],['KEY_Z','z','я'],['KEY_X','x','ч'],['KEY_C','c','с'],['KEY_V','v','м'],['KEY_B','b','и'],['KEY_N','n','т'],['KEY_M','m','ь'],['KEY_COMMA',',','б'],['KEY_DOT','.','ю'],['KEY_SLASH','/','.'],['KEY_RIGHTSHIFT','Shift','Shift']],
 [['KEY_LEFTCTRL','Ctrl','Ctrl'],['KEY_LEFTALT','Alt','Alt'],['KEY_LEFTMETA','Super','Super'],['KEY_SPACE','Пробіл','Пробіл'],['KEY_RIGHTALT','AltGr','AltGr'],['KEY_DELETE','Del','Del']]
];
export const shiftLabels = {
 en: {'KEY_GRAVE':'~','KEY_1':'!','KEY_2':'@','KEY_3':'#','KEY_4':'$','KEY_5':'%','KEY_6':'^','KEY_7':'&','KEY_8':'*','KEY_9':'(','KEY_0':')','KEY_MINUS':'_','KEY_EQUAL':'+','KEY_LEFTBRACE':'{','KEY_RIGHTBRACE':'}','KEY_BACKSLASH':'|','KEY_SEMICOLON':':','KEY_APOSTROPHE':'"','KEY_COMMA':'<','KEY_DOT':'>','KEY_SLASH':'?'},
 uk: {'KEY_GRAVE':'ʼ','KEY_1':'!','KEY_2':'"','KEY_3':'№','KEY_4':';','KEY_5':'%','KEY_6':':','KEY_7':'?','KEY_8':'*','KEY_9':'(','KEY_0':')','KEY_MINUS':'_','KEY_EQUAL':'+','KEY_SLASH':','}
};
export const modifiers = new Set(['KEY_LEFTSHIFT','KEY_RIGHTSHIFT','KEY_LEFTCTRL','KEY_LEFTALT','KEY_LEFTMETA','KEY_RIGHTALT']);
export const layoutChords = {'alt-shift':['KEY_LEFTALT','KEY_LEFTSHIFT'],
  'ctrl-shift':['KEY_LEFTCTRL','KEY_LEFTSHIFT'], 'super-space':['KEY_LEFTMETA','KEY_SPACE']};
