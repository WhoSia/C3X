//! Rust accelerator for the C3X research-only orthodox chess rule oracle.
//!
//! Mirrors `harness/c3x_rule_oracle.py` (Board, attackers, checks, is_ep, pseudo,
//! push, legal, uci, parse_move, perft, pins, passed, evasion_mask) bit for bit.
//! The Python oracle stays the authority; this binary is an independent fast path
//! checked by `tests/test_rule_oracle_rust_parity.py`.
use std::collections::{BTreeMap, BTreeSet};
use std::env;
use std::io::{self, BufRead};

const FILES: [char; 8] = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'];
const DIR: [(i32, i32); 8] = [
    (1, 0),
    (-1, 0),
    (0, 1),
    (0, -1),
    (1, 1),
    (1, -1),
    (-1, 1),
    (-1, -1),
];
const KN: [(i32, i32); 8] = [
    (1, 2),
    (2, 1),
    (2, -1),
    (1, -2),
    (-1, -2),
    (-2, -1),
    (-2, 1),
    (-1, 2),
];

/// A move: from square, to square, promotion piece (`' '` when none).
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
struct Mv {
    f: usize,
    t: usize,
    promo: char,
}

#[derive(Clone, Debug)]
struct Board {
    b: [u8; 64],
    turn: i8,
    rights: String,
    ep: Option<usize>,
    half: i32,
    full: i32,
}

fn idx(s: &str) -> usize {
    let bytes = s.as_bytes();
    let file = (bytes[0] as char as u8 - b'a') as usize;
    let rank = (bytes[1] as char as u8 - b'1') as usize;
    file + 8 * rank
}

fn sq(i: usize) -> String {
    format!("{}{}", FILES[i % 8], i / 8 + 1)
}

fn step(i: usize, dx: i32, dy: i32) -> Option<usize> {
    let x = (i % 8) as i32 + dx;
    let y = (i / 8) as i32 + dy;
    if (0..8).contains(&x) && (0..8).contains(&y) {
        Some((y * 8 + x) as usize)
    } else {
        None
    }
}

fn color(p: u8) -> i8 {
    if p == b'.' {
        0
    } else if (p as char).is_ascii_uppercase() {
        1
    } else {
        -1
    }
}

fn king(c: i8) -> u8 {
    if c == 1 {
        b'K'
    } else {
        b'k'
    }
}

impl Board {
    fn parse(fen: &str) -> Result<Board, String> {
        let parts: Vec<&str> = fen.split_whitespace().collect();
        if parts.len() != 6 {
            return Err("fen".into());
        }
        let mut rows: Vec<String> = Vec::new();
        for rank in parts[0].split('/').rev() {
            let mut row = String::new();
            for p in rank.chars() {
                if p.is_ascii_digit() {
                    let n = p.to_digit(10).unwrap() as usize;
                    for _ in 0..n {
                        row.push('.');
                    }
                } else {
                    row.push(p);
                }
            }
            if row.len() != 8 || row.chars().any(|c| !".PNBRQKpnbrqk".contains(c)) {
                return Err("rank".into());
            }
            rows.push(row);
        }
        let joined: String = rows.concat();
        let bytes = joined.as_bytes();
        if bytes.len() != 64
            || joined.matches('K').count() != 1
            || joined.matches('k').count() != 1
            || !(parts[1] == "w" || parts[1] == "b")
        {
            return Err("fen".into());
        }
        let mut b = [0u8; 64];
        b.copy_from_slice(bytes);
        let rights = if parts[2] == "-" {
            String::new()
        } else {
            parts[2].to_string()
        };
        let ep = if parts[3] == "-" {
            None
        } else {
            Some(idx(parts[3]))
        };
        let half: i32 = parts[4].parse().map_err(|_| "fen".to_string())?;
        let full: i32 = parts[5].parse().map_err(|_| "fen".to_string())?;
        let turn = if parts[1] == "w" { 1 } else { -1 };
        Ok(Board {
            b,
            turn,
            rights,
            ep,
            half,
            full,
        })
    }

    fn attackers(&self, t: usize, c: i8) -> Vec<usize> {
        let mut out: Vec<usize> = Vec::new();
        for (dx, dy) in DIR.iter() {
            let mut s = step(t, *dx, *dy);
            let mut distance = 1;
            while let Some(sq) = s {
                let p = self.b[sq];
                if p != b'.' {
                    if color(p) == c {
                        let k = (p as char).to_ascii_lowercase();
                        let diag = *dx != 0 && *dy != 0;
                        let slider = if diag { 'b' } else { 'r' };
                        if k == 'q'
                            || k == slider
                            || (distance == 1
                                && (k == 'k'
                                    || (k == 'p' && diag && *dy == -(c as i32))))
                        {
                            out.push(sq);
                        }
                    }
                    break;
                }
                s = step(sq, *dx, *dy);
                distance += 1;
            }
        }
        for (dx, dy) in KN.iter() {
            if let Some(sq) = step(t, *dx, *dy) {
                if self.b[sq] == if c == 1 { b'N' } else { b'n' } {
                    out.push(sq);
                }
            }
        }
        out
    }

    fn checks(&self, c: i8) -> Vec<usize> {
        let k = self.b.iter().position(|&p| p == king(c)).unwrap();
        self.attackers(k, -c)
    }

    fn is_ep(&self, m: &Mv) -> bool {
        let (f, t) = (m.f, m.t);
        (self.b[f] as char).to_ascii_lowercase() == 'p'
            && self.ep == Some(t)
            && self.b[t] == b'.'
            && f % 8 != t % 8
    }

    fn pseudo(&self) -> Vec<Mv> {
        let mut out: Vec<Mv> = Vec::new();
        let c = self.turn;
        let c_i = c as i32;
        for f in 0..64usize {
            let p = self.b[f];
            if color(p) != c {
                continue;
            }
            let k = (p as char).to_ascii_lowercase();
            if k == 'p' {
                let t = match step(f, 0, c_i) {
                    Some(x) => x,
                    None => continue,
                };
                let mut targets: Vec<usize> = Vec::new();
                if self.b[t] == b'.' {
                    targets.push(t);
                    if let Some(u) = step(t, 0, c_i) {
                        let start_rank = if c == 1 { 1 } else { 6 };
                        if f / 8 == start_rank && self.b[u] == b'.' {
                            targets.push(u);
                        }
                    }
                }
                for dx in [-1i32, 1] {
                    if let Some(u) = step(f, dx, c_i) {
                        let cap_enemy = color(self.b[u]) == -c && (self.b[u] as char).to_ascii_lowercase() != 'k';
                        let ep_sq = (u as i32 - 8 * c_i) as usize;
                        let cap_ep = self.ep == Some(u)
                            && self.b[u] == b'.'
                            && self.b[ep_sq] == if c == 1 { b'p' } else { b'P' };
                        if cap_enemy || cap_ep {
                            targets.push(u);
                        }
                    }
                }
                for u in targets {
                    if u / 8 == 0 || u / 8 == 7 {
                        for promo in ['q', 'r', 'b', 'n'] {
                            out.push(Mv { f, t: u, promo });
                        }
                    } else {
                        out.push(Mv { f, t: u, promo: ' ' });
                    }
                }
            } else {
                let dirs: &[(i32, i32)] = match k {
                    'n' => &KN,
                    'r' => &DIR[..4],
                    'b' => &DIR[4..],
                    _ => &DIR,
                };
                for (dx, dy) in dirs.iter() {
                    let mut t = step(f, *dx, *dy);
                    while let Some(tt) = t {
                        if color(self.b[tt]) == c || (self.b[tt] as char).to_ascii_lowercase() == 'k' {
                            break;
                        }
                        out.push(Mv { f, t: tt, promo: ' ' });
                        if self.b[tt] != b'.' || k == 'n' || k == 'k' {
                            break;
                        }
                        t = step(tt, *dx, *dy);
                    }
                }
                let home: usize = if c == 1 { 4 } else { 60 };
                if k == 'k' && f == home && self.checks(c).is_empty() {
                    let castle: [(i32, char, usize, &[i32]); 2] = [
                        (1, 'K', home + 3, &[1, 2]),
                        (-1, 'Q', home - 4, &[-1, -2, -3]),
                    ];
                    for (sign, flag, rook, gaps) in castle.iter() {
                        let flag_c = if c == 1 {
                            *flag
                        } else {
                            (*flag as u8 as char).to_ascii_lowercase()
                        };
                        let rook_c = if c == 1 { b'R' } else { b'r' };
                        if !self.rights.contains(flag_c)
                            || self.b[*rook] != rook_c
                            || gaps
                                .iter()
                                .any(|d| self.b[(home as i32 + d) as usize] != b'.')
                        {
                            continue;
                        }
                        let one = Mv {
                            f,
                            t: (f as i32 + sign) as usize,
                            promo: ' ',
                        };
                        if self.push(&one).checks(c).is_empty() {
                            out.push(Mv {
                                f,
                                t: (f as i32 + 2 * sign) as usize,
                                promo: ' ',
                            });
                        }
                    }
                }
            }
        }
        out
    }

    fn push(&self, m: &Mv) -> Board {
        let (f, t, promo) = (m.f, m.t, m.promo);
        let mut b = self.b;
        let p = b[f];
        let mut capt = b[t];
        let c = self.turn;
        b[f] = b'.';
        b[t] = if promo != ' ' && c == 1 {
            (promo as u8 as char).to_ascii_uppercase() as u8
        } else if promo != ' ' {
            promo as u8
        } else {
            p
        };
        if self.is_ep(m) {
            b[(t as i32 - 8 * c as i32) as usize] = b'.';
            capt = b'p';
        }
        let mut rights = self.rights.clone();
        if (p as char).to_ascii_lowercase() == 'k' {
            rights.retain(|r| color(r as u8) != c);
            if (t as i32 - f as i32).abs() == 2 {
                let (rook, dest) = if t > f {
                    (f + 3, f + 1)
                } else {
                    (f - 4, f - 1)
                };
                b[dest] = b[rook];
                b[rook] = b'.';
            }
        }
        for (s, r) in [(0usize, 'Q'), (7, 'K'), (56, 'q'), (63, 'k')] {
            if f == s || t == s {
                rights = rights.replace(r, "");
            }
        }
        let ep = if (p as char).to_ascii_lowercase() == 'p' && (f as i32 - t as i32).abs() == 16 {
            Some((f + t) / 2)
        } else {
            None
        };
        let half = if (p as char).to_ascii_lowercase() == 'p' || capt != b'.' {
            0
        } else {
            self.half + 1
        };
        let full = self.full + if c == -1 { 1 } else { 0 };
        Board {
            b,
            turn: -c,
            rights,
            ep,
            half,
            full,
        }
    }

    fn legal(&self) -> Vec<Mv> {
        self.pseudo()
            .into_iter()
            .filter(|m| self.push(m).checks(self.turn).is_empty())
            .collect()
    }

    fn perft(&self, d: u32) -> u64 {
        if d == 0 {
            return 1;
        }
        let mut n = 0u64;
        for m in self.legal() {
            n += self.push(&m).perft(d - 1);
        }
        n
    }

    fn pins(&self) -> BTreeMap<usize, BTreeSet<usize>> {
        let c = self.turn;
        let k = self.b.iter().position(|&p| p == king(c)).unwrap();
        let mut out: BTreeMap<usize, BTreeSet<usize>> = BTreeMap::new();
        for (dx, dy) in DIR.iter() {
            let mut s = step(k, *dx, *dy);
            let mut ray: BTreeSet<usize> = BTreeSet::new();
            let mut front: Option<usize> = None;
            while let Some(sq) = s {
                ray.insert(sq);
                let p = self.b[sq];
                if p != b'.' {
                    if front.is_none() && color(p) == c {
                        front = Some(sq);
                    } else {
                        if let Some(fr) = front {
                            let diag = *dx != 0 && *dy != 0;
                            let slider = if diag { 'b' } else { 'r' };
                            if color(p) == -c
                                && ((p as char).to_ascii_lowercase() == 'q'
                                    || (p as char).to_ascii_lowercase() == slider)
                            {
                                out.insert(fr, ray.clone());
                            }
                        }
                        break;
                    }
                }
                s = step(sq, *dx, *dy);
            }
        }
        out
    }

    fn passed(&self, f: usize) -> bool {
        let c = color(self.b[f]);
        let opp = if c == 1 { b'p' } else { b'P' };
        for (i, &p) in self.b.iter().enumerate() {
            if p == opp
                && ((i % 8) as i32 - (f % 8) as i32).abs() <= 1
                && ((i / 8) as i32 - (f / 8) as i32) * (c as i32) > 0
            {
                return false;
            }
        }
        true
    }

    fn evasion_mask(&self) -> BTreeSet<usize> {
        let k = self.b.iter().position(|&p| p == king(self.turn)).unwrap();
        let mut mask: BTreeSet<usize> = (0..64).collect();
        for a in self.checks(self.turn) {
            let mut possible: BTreeSet<usize> = BTreeSet::new();
            possible.insert(a);
            let p = (self.b[a] as char).to_ascii_lowercase();
            if p == 'q' || p == 'r' || p == 'b' {
                let dx = ((a % 8) > (k % 8)) as i32 - ((a % 8) < (k % 8)) as i32;
                let dy = ((a / 8) > (k / 8)) as i32 - ((a / 8) < (k / 8)) as i32;
                let mut s = step(k, dx, dy);
                while let Some(sq) = s {
                    if sq == a {
                        break;
                    }
                    possible.insert(sq);
                    s = step(sq, dx, dy);
                }
            }
            mask = mask.intersection(&possible).copied().collect();
        }
        mask
    }
}

fn uci(m: &Mv) -> String {
    let mut s = format!("{}{}", sq(m.f), sq(m.t));
    if m.promo != ' ' {
        s.push(m.promo);
    }
    s
}

#[allow(dead_code)]
fn parse_move(u: &str) -> Mv {
    let promo = if u.len() >= 5 {
        u.as_bytes()[4] as char
    } else {
        ' '
    };
    Mv {
        f: idx(&u[0..2]),
        t: idx(&u[2..4]),
        promo,
    }
}

fn sorted_uci(b: &Board) -> Vec<String> {
    let mut v: Vec<String> = b.legal().iter().map(uci).collect();
    v.sort();
    v
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: c3x-rule-oracle perft <FEN> <depth> | legal <FEN> | pins <FEN> | evasion <FEN> | passed <FEN> <square> | batch-perft <depth> | batch-legal");
        std::process::exit(2);
    }
    let cmd = args[1].as_str();
    match cmd {
        "perft" => {
            let b = Board::parse(&args[2]).expect("fen");
            let d: u32 = args[3].parse().expect("depth");
            println!("{}", b.perft(d));
        }
        "legal" => {
            let b = Board::parse(&args[2]).expect("fen");
            for u in sorted_uci(&b) {
                println!("{}", u);
            }
        }
        "pins" => {
            let b = Board::parse(&args[2]).expect("fen");
            for (fr, ray) in b.pins() {
                let names: Vec<String> = ray.iter().map(|&s| sq(s)).collect();
                println!("{}:{}", sq(fr), names.join(","));
            }
        }
        "evasion" => {
            let b = Board::parse(&args[2]).expect("fen");
            let names: Vec<String> = b.evasion_mask().iter().map(|&s| sq(s)).collect();
            println!("{}", names.join(","));
        }
        "passed" => {
            let b = Board::parse(&args[2]).expect("fen");
            let f = idx(&args[3]);
            println!("{}", b.passed(f));
        }
        "batch-perft" => {
            let d: u32 = args[2].parse().expect("depth");
            let stdin = io::stdin();
            for line in stdin.lock().lines() {
                let line = line.expect("stdin line");
                let fen = line.trim();
                if fen.is_empty() {
                    continue;
                }
                let b = Board::parse(fen).expect("fen");
                println!("{}", b.perft(d));
            }
        }
        "batch-legal" => {
            let stdin = io::stdin();
            for line in stdin.lock().lines() {
                let line = line.expect("stdin line");
                let fen = line.trim();
                if fen.is_empty() {
                    continue;
                }
                let b = Board::parse(fen).expect("fen");
                println!("{}", sorted_uci(&b).join(" "));
            }
        }
        _ => {
            eprintln!("unknown command: {}", cmd);
            std::process::exit(2);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const START: &str = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
    const KIWIPETE: &str = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1";

    #[test]
    fn perft_anchors() {
        let b = Board::parse(START).unwrap();
        assert_eq!(b.perft(1), 20);
        assert_eq!(b.perft(2), 400);
        assert_eq!(b.perft(3), 8902);
        let k = Board::parse(KIWIPETE).unwrap();
        assert_eq!(k.perft(1), 48);
        assert_eq!(k.perft(2), 2039);
        assert_eq!(k.perft(3), 97862);
    }

    #[test]
    fn castling_uci_present() {
        let b = Board::parse("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1").unwrap();
        let m = sorted_uci(&b);
        assert!(m.contains(&"e1g1".to_string()));
        assert!(m.contains(&"e1c1".to_string()));
    }
}
