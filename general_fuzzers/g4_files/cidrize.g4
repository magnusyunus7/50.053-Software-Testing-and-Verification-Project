grammar CIDR;

// Parser rules

cidr
    : ipv4 '/' prefix EOF
    ;

ipv4
    : octet '.' octet '.' octet '.' octet
    ;

prefix
    : NUMBER
    ;

// Lexer rules

octet
    : NUMBER
    ;

// --- Tokens ---

NUMBER
    : [0-9]+
    ;

DOT
    : '.'
    ;

SLASH
    : '/'
    ;

WS
    : [ \t\r\n]+ -> skip
    ;