grammar RandInt;

// Entry rule
start : integer EOF ;

// Integer can be positive or negative
integer
    : SIGN? number
    ;

// Number is one or more digits
number
    : digit+
    ;

// Digits 0–9
digit
    : '0'
    | '1'
    | '2'
    | '3'
    | '4'
    | '5'
    | '6'
    | '7'
    | '8'
    | '9'
    ;

// Optional sign
SIGN
    : '+'
    | '-'
    ;

// Skip whitespace (important for generators/parsers)
WS
    : [ \t\r\n]+ -> skip
    ;