"""Bounded, local screenshot comparison. Scores describe pixels, not functionality."""
import base64
from io import BytesIO
from PIL import Image, ImageChops, ImageStat

THRESHOLD = 16

def compare_pixels(original, archive, threshold=THRESHOLD):
    with Image.open(BytesIO(original)) as a, Image.open(BytesIO(archive)) as b:
        a, b = a.convert('RGB'), b.convert('RGB')
    if a.size != b.size:
        raise ValueError('Screenshots must have identical dimensions.')
    diff = ImageChops.difference(a, b)
    r,g,bl = diff.split()
    maxdiff = ImageChops.lighter(ImageChops.lighter(r,g),bl)
    histogram = maxdiff.histogram()
    total = a.width*a.height
    changed = total-sum(histogram[:threshold+1])
    exact = histogram[0]
    mean = sum(ImageStat.Stat(diff).mean)/3
    mask = maxdiff.point(lambda p: 255 if p>threshold else 0)
    background = a.convert('L').convert('RGB').point(lambda p: int(p*.32+150))
    overlay = Image.composite(Image.new('RGB',a.size,(181,50,45)),background,mask)
    out=BytesIO(); overlay.save(out,format='PNG',optimize=True)
    return {'width':a.width,'height':a.height,'threshold':threshold,'changed_pixels':changed,
            'matching_percent':round(100*(total-changed)/total,2),
            'exact_percent':round(100*exact/total,2),'mean_channel_error':round(mean,3),
            'changed_bbox':mask.getbbox(),'diff_png':out.getvalue()}

def uri(data):
    return 'data:image/png;base64,'+base64.b64encode(data).decode('ascii')

def audit(browser, original, html, width, height=900):
    """Render exported HTML, with all network requests denied and JS disabled."""
    ctx=browser.new_context(viewport={'width':width,'height':height}, device_scale_factor=1,
                            java_script_enabled=False, offline=True, service_workers='block',accept_downloads=False)
    blocked=[]
    try:
        def deny(route):
            blocked.append(route.request.resource_type)
            route.abort()
        ctx.route('**/*',deny)
        page=ctx.new_page()
        page.set_content(html,wait_until='load',timeout=15000)
        screenshot=page.screenshot(animations='disabled',timeout=10000)
        result=compare_pixels(original,screenshot)
        diff=result.pop('diff_png')
        return {'status':'ok',**result,'blocked_requests':len(blocked),
                'original':uri(original),'archive':uri(screenshot),'diff':uri(diff),
                'scope':'Initial viewport; provenance banner and disabled controls included.'}
    finally:ctx.close()
