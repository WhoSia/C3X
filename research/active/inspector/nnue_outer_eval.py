"""SF16 source arithmetic for evaluation after raw NNUE readout.

Inputs such as PSQ, material, optimism and rule50 must be independently
observed/reconstructed. This is not a native trace, CP conversion or search.
"""
SOURCE = '68e1e9b3811e16cad014b590d7443b9063b3eb52'
OUTPUT_SCALE = 16
TB_LIMIT = 32000 - 2*246 - 1


def checked(x):
    if type(x) is not int or not -2**31 < x < 2**31:
        raise ValueError('OUTER_INT32_SCOPE')
    return x


def div(n, d):
    checked(n)
    return (1 if n >= 0 else -1)*(abs(n)//d)


def evaluate(*, use_nnue, psq, non_pawn_material, optimism, rule50,
             psqt=None, positional=None, classical=None):
    if type(use_nnue) is not bool:
        raise ValueError('OUTER_MODE')
    for x in (psq,non_pawn_material,optimism,rule50): checked(x)
    if non_pawn_material < 0 or rule50 < 0:
        raise ValueError('OUTER_POSITION_SCOPE')
    terms = {'source':SOURCE,'psq':psq,'non_pawn_material':non_pawn_material,
             'optimism_input':optimism,'rule50':rule50}
    if not use_nnue or abs(psq)>2048:
        if classical is None:
            return {**terms,'status':'HOLD','reason':'CLASSICAL_VALUE_REQUIRED'}
        value = checked(classical)
        terms.update(mode='CLASSICAL',classical=value)
    else:
        if psqt is None or positional is None:
            return {**terms,'status':'HOLD','reason':'RAW_NNUE_REQUIRED'}
        checked(psqt); checked(positional)
        complexity=div(abs(checked(psqt-positional)),OUTPUT_SCALE)
        numerator=checked(checked(1000*psqt)+checked(1048*positional))
        nnue=div(numerator,1024*OUTPUT_SCALE)
        adjustment=div(checked(optimism*checked(complexity+abs(checked(psq-nnue)))),512)
        adjusted=checked(optimism+adjustment)
        npm=div(non_pawn_material,64)
        value=div(checked(checked(nnue*(945+npm))+checked(adjusted*(150+npm))),1024)
        terms.update(mode='NNUE',raw_psqt=psqt,raw_positional=positional,
                     unadjusted_nnue=div(checked(psqt+positional),OUTPUT_SCALE),
                     adjusted_nnue=nnue,complexity=complexity,optimism_adjustment=adjustment,
                     optimism_adjusted=adjusted,npm_scaled=npm)
    damped=div(checked(value*checked(200-rule50)),214)
    return {**terms,'status':'RECONSTRUCTED_ARITHMETIC','before_rule50':value,
            'after_rule50':damped,'final_internal_value':min(TB_LIMIT,max(-TB_LIMIT,damped)),
            'scope':'provided inputs; unchecked position legality, no native parity or causal search claim'}
