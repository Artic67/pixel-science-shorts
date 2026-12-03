"""psl.sprites: depth order by ground contact (R1), sprite figure proportions (R2), knot crossings (R4)."""
import numpy as np

from psl import sprites


def test_draw_by_ground_orders_back_to_front():
    log = []
    items = [(300, lambda: log.append("car")), (120, lambda: log.append("house")), (200, lambda: log.append("road"))]
    assert sprites.draw_by_ground(items) == [120, 200, 300]
    assert log == ["house", "road", "car"]


def test_grid_sprite(pal):
    im = sprites.grid_sprite([".a.", "aba"], {"a": "white", "b": "gold"}, pal, scale=2)
    a = np.asarray(im)
    assert im.size == (6, 4) and a[0, 0, 3] == 0 and a[0, 2, 3] == 255


def test_astronaut_proportions_and_poses(pal):
    for pose in sprites.POSES:
        p = sprites.proportions(pose)
        assert 5.5 <= p["heads_tall"] <= 6.5
        assert p["leg_share"] >= 0.30            # crouch shortens the visible leg; standing value checked below
        assert p["limb_thickness_heads"] >= 0.5 and 0.8 <= p["pack_depth_heads"] <= 1.0
        im, feet = sprites.astronaut(pal, pose)
        a = np.asarray(im)[..., 3] > 0
        ys = np.nonzero(a)[0]
        assert ys.max() <= feet[1] + 1               # soles on the feet line
    assert sprites.proportions("stand")["leg_share"] >= 0.45
    im, _ = sprites.astronaut(pal, "stand")
    h = np.ptp(np.nonzero(np.asarray(im)[..., 3] > 0)[0]) + 1
    assert 62 <= h <= 68 and h * 4 >= 240           # at least 240 px on the 1080 x 1920 frame


def test_cast_shadow_follows_light(pal):
    from psl.canvas import Canvas
    cv = Canvas(300, 200, pal)
    im, feet = sprites.astronaut(pal, "stand")
    sprites.cast_shadow(cv, im, 20, 150 - feet[1], feet, 150, "slate3")
    a = np.asarray(cv.im)[..., 3] > 0
    ys, xs = np.nonzero(a)
    assert xs.max() - (20 + feet[0]) >= 1.4 * 64     # long shadow to the right, about 1.5 x the height


def test_knot_crossings():
    assert sprites.knot_crossings("trefoil") == 3
    assert sprites.knot_crossings("figure8") == 4
    segs = sprites.knot_segments("trefoil")
    assert all(segs[i][2] <= segs[i + 1][2] for i in range(len(segs) - 1))
