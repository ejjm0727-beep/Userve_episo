import 'package:flutter/material.dart';
import 'package:flutter_svg/flutter_svg.dart';

const Map<String, String> _paths = {
  'home':
      '<path d="M3 11.5 12 4l9 7.5"/><path d="M5.5 10v10h13V10M9 20v-6h6v6"/>',
  'users':
      '<circle cx="9" cy="8" r="3"/><path d="M3.5 20c.3-4 2.2-6 5.5-6s5.2 2 5.5 6"/><path d="M16 5.5a3 3 0 0 1 0 5.8M17 14c2.3.4 3.4 2.3 3.5 5"/>',
  'book':
      '<path d="M4 5.5c3.2-.7 5.9 0 8 2.2v12c-2.1-2.2-4.8-2.9-8-2.2z"/><path d="M20 5.5c-3.2-.7-5.9 0-8 2.2v12c2.1-2.2 4.8-2.9 8-2.2z"/>',
  'plus': '<path d="M12 5v14M5 12h14"/>',
  'chevron': '<path d="m9 5 7 7-7 7"/>',
  'back': '<path d="m15 5-7 7 7 7"/>',
  'search': '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4"/>',
  'bell': '<path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 7h18s-3 0-3-7"/><path d="M10 20h4"/>',
  'mic':
      '<rect x="8" y="3" width="8" height="13" rx="4"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
  'pause': '<path d="M9 7v10M15 7v10"/>',
  'play': '<path d="m9 6 10 6-10 6z"/>',
  'check': '<path d="m5 12 4 4L19 6"/>',
  'close': '<path d="m6 6 12 12M18 6 6 18"/>',
  'spark':
      '<path d="m12 2 1.5 5.5L19 9l-5.5 1.5L12 16l-1.5-5.5L5 9l5.5-1.5z"/><path d="m19 15 .7 2.3L22 18l-2.3.7L19 21l-.7-2.3L16 18l2.3-.7z"/>',
  'more':
      '<circle cx="5" cy="12" r="1" fill="currentColor"/><circle cx="12" cy="12" r="1" fill="currentColor"/><circle cx="19" cy="12" r="1" fill="currentColor"/>',
  'trash': '<path d="M4 7h16M9 7V4h6v3M7 7l1 14h8l1-14M10 11v6M14 11v6"/>',
  'edit': '<path d="m4 20 4.5-1 10-10-3.5-3.5-10 10zM13.5 7l3.5 3.5"/>',
  'headphones':
      '<path d="M4 14v-2a8 8 0 0 1 16 0v2"/><path d="M4 14h3v6H5a1 1 0 0 1-1-1zM20 14h-3v6h2a1 1 0 0 0 1-1z"/>',
  'camera':
      '<path d="M4 8h4l1.5-2h5L16 8h4v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
  'clock': '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
  'qr': '<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><path d="M14 14h3v3M20 14v1M14 20h3M20 18v3"/>',
  'send': '<path d="m3 4 18 8-18 8 3-8zM6 12h15"/>',
  'userPlus':
      '<circle cx="10" cy="8" r="3.5"/><path d="M3.5 20c.3-4.2 2.6-6.5 6.5-6.5 1.7 0 3.1.4 4.2 1.3M18 13v7M14.5 16.5h7"/>',
  'pin': '<path d="m14.5 3.5 6 6-3.5 1-3 3-.5 4.5-8-8 4.5-.5 3-3zM9.5 14.5 4 20"/>',
  'scan':
      '<path d="M4 8V6a2 2 0 0 1 2-2h2M16 4h2a2 2 0 0 1 2 2v2M20 16v2a2 2 0 0 1-2 2h-2M8 20H6a2 2 0 0 1-2-2v-2M4 12h16"/>',
  'volume': '<path d="M5 10v4h4l5 4V6l-5 4z"/><path d="M17 9a4 4 0 0 1 0 6"/>',
};

/// React의 <Icon name size stroke/> 와 동일한 24x24 stroke 아이콘.
class Ico extends StatelessWidget {
  final String name;
  final double size;
  final double stroke;
  final Color? color;
  final Color fill;
  const Ico(this.name,
      {super.key,
      this.size = 22,
      this.stroke = 1.9,
      this.color,
      this.fill = Colors.transparent});

  String _hex(Color c) =>
      '#${(c.toARGB32() & 0xFFFFFF).toRadixString(16).padLeft(6, '0')}';

  @override
  Widget build(BuildContext context) {
    final col = color ?? DefaultTextStyle.of(context).style.color ?? Colors.black;
    final c = _hex(col);
    final f = fill == Colors.transparent ? 'none' : _hex(fill);
    final body = _paths[name]!.replaceAll('currentColor', c);
    final svg =
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="$f" stroke="$c" stroke-width="$stroke" stroke-linecap="round" stroke-linejoin="round">$body</svg>';
    return SvgPicture.string(svg, width: size, height: size);
  }
}
