import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

class C {
  static const purple = Color(0xFFCDB7F5);
  static const purpleDark = Color(0xFF694BA0);
  static const purpleDeep = Color(0xFF30263F);
  static const lavender = Color(0xFFF0EAFF);
  static const pale = Color(0xFFFFFEF4);
  static const yellow = Color(0xFFE8FF79);
  static const butter = Color(0xFFFFFCE0);
  static const background = Color(0xFFF8F5FF);
  static const backgroundStrong = Color(0xFFF1EAFF);
  static const ink = Color(0xFF2D2735);
  static const muted = Color(0xFF706A78);
  static const line = Color(0xFFECE6F3);
  static const green = Color(0xFF4CA98B);
  static const red = Color(0xFFE85E66);
  static const outer = Color(0xFFF0EDFA);
}

// 기본 글꼴: 티머니 둥근바람 Regular (굵기 w는 무시)
TextStyle noto(double size,
        {FontWeight w = FontWeight.w400,
        Color color = C.ink,
        double? height,
        double? ls,
        List<Shadow>? shadows}) =>
    TextStyle(
        fontFamily: 'TmoneyRound',
        fontSize: size,
        fontWeight: FontWeight.w400,
        color: color,
        height: height,
        letterSpacing: ls,
        shadows: shadows);

TextStyle dm(double size,
        {FontWeight w = FontWeight.w700, Color color = C.ink, double? ls}) =>
    TextStyle(
        fontFamily: 'TmoneyRound',
        fontSize: size,
        fontWeight: FontWeight.w400,
        color: color,
        letterSpacing: ls);

String asset(String p) => 'assets/images/$p';

/// 강조용 티머니 둥근바람 ExtraBold
TextStyle jalnan(double size, {Color color = C.ink, double? height, double? ls, List<Shadow>? shadows}) =>
    TextStyle(fontFamily: 'TmoneyRound', fontSize: size, color: color, height: height, letterSpacing: ls, shadows: shadows, fontWeight: FontWeight.w800);
