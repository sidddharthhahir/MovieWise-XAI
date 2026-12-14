import logging
import os

import joblib
import numpy as np
from django.conf import settings
from core.models import Movie, Rating
from django.contrib.auth.models import User
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


logger = logging.getLogger(__name__)
ART=os.path.join(settings.MODEL_DIR,'lightfm_artifacts.pkl')

def _rated_movie_ids(user_id):
    """IDs of every movie the user has rated (any value)."""
    return set(Rating.objects.filter(user_id=user_id).values_list('movie_id', flat=True))


def _top_unrated(ranked, rated_ids, k, key=lambda x: x):
    """Take k + len(rated_ids) candidates from a ranked list, drop rated ones, keep k."""
    candidates = ranked[:k + len(rated_ids)]
    return [c for c in candidates if key(c) not in rated_ids][:k]


def content_based_recommendations(user_id, k=12):
    """Content-based recommendations using movie overviews and user preferences."""
    all_movies = list(Movie.objects.all())
    if not all_movies:
        return []
    
    rated_ids = _rated_movie_ids(user_id)
    user_ratings = Rating.objects.filter(user_id=user_id)
    if not user_ratings:
        popular = sorted(all_movies, key=lambda m: (m.vote or 0) * 0.6 + (m.popularity or 0) * 0.4, reverse=True)
        return _top_unrated(popular, rated_ids, k, key=lambda m: m.id)
    
    movie_texts = []
    for movie in all_movies:
        text = f"{movie.title} {movie.overview or ''}"
        movie_texts.append(text)
    
    vectorizer = TfidfVectorizer(max_features=5000, stop_words='english', ngram_range=(1, 2))
    tfidf_matrix = vectorizer.fit_transform(movie_texts)
    
    preferred_movies = [r.movie for r in user_ratings if r.value >= 4]
    
    if not preferred_movies:
        popular = sorted(all_movies, key=lambda m: (m.vote or 0) * 0.6 + (m.popularity or 0) * 0.4, reverse=True)
        return _top_unrated(popular, rated_ids, k, key=lambda m: m.id)
    
    preferred_indices = [all_movies.index(movie) for movie in preferred_movies if movie in all_movies]
    movie_scores = {}
    # TMDB popularity is unbounded (often in the hundreds) while votes are 0-10;
    # log-scale it to 0-10 too, or one viral title outranks every similar film.
    log_max_pop = np.log1p(max((m.popularity or 0) for m in all_movies)) or 1.0
    
    for i, movie in enumerate(all_movies):
        if movie in preferred_movies:
            continue

        similarities = []
        for pref_idx in preferred_indices:
            similarity = cosine_similarity(tfidf_matrix[i], tfidf_matrix[pref_idx])[0][0]
            similarities.append(similarity)
        
        avg_similarity = np.mean(similarities) if similarities else 0

        quality_score = (movie.vote or 0) * 0.6 + np.log1p(movie.popularity or 0) / log_max_pop * 10 * 0.4
        final_score = avg_similarity * quality_score
        movie_scores[movie.id] = final_score

    sorted_movies = sorted(all_movies, key=lambda m: movie_scores.get(m.id, 0), reverse=True)
    return _top_unrated(sorted_movies, rated_ids, k, key=lambda m: m.id)

def _train_fallback():
    movies=list(Movie.objects.all())
    if not movies:
        joblib.dump({'model':None,'items':[],'mode':'fallback'}, ART); return ART
    maxp=max([m.popularity or 0 for m in movies]) or 1.0
    scores={m.id: 0.6*((m.vote or 0)/10.0) + 0.4*((m.popularity or 0)/maxp) for m in movies}
    joblib.dump({'model':scores,'items':[m.id for m in movies],'mode':'fallback'}, ART); return ART
def train_and_save(epochs=8):
    try:
        from lightfm import LightFM
        from lightfm.data import Dataset
    except Exception as e:
        logger.warning("LightFM import failed, using fallback: %s", e)
        return _train_fallback()
    
    users=list(User.objects.values_list('id', flat=True)) or [1]
    items=list(Movie.objects.values_list('id', flat=True))
    
    if not items:
        logger.warning("No movies found in database, using fallback model")
        return _train_fallback()

    logger.info("Training recommender with %s users and %s items", len(users), len(items))
    
    ds=Dataset(); ds.fit(users, items)
    
    if Rating.objects.exists():
        logger.info("Using %s existing ratings", Rating.objects.count())
        triples=((r.user_id or 1, r.movie_id, float(r.value)) for r in Rating.objects.all())
    else:
        logger.info("No ratings found, using popularity as proxy interactions")
        triples=((1, m.id, float(m.popularity or 1.0)) for m in Movie.objects.all())
    
    try:
        (mat,_)=ds.build_interactions(triples)
    except Exception as e:
        logger.exception("Failed to build interaction matrix: %s", e)
        return _train_fallback()
    
    try:
        model=LightFM(loss='warp')
        model.fit(mat, epochs=epochs, num_threads=2)
    except Exception as e:
        logger.exception("LightFM training failed: %s", e)
        return _train_fallback()

    joblib.dump({'model':model,'items':items,'mode':'lightfm'}, ART)
    logger.info("Saved LightFM model to %s", ART)
    return ART
def load_artifacts():
    if not os.path.exists(ART): train_and_save(epochs=4)
    return joblib.load(ART)
def recommender_mode():
    """MOVIEWISE_RECOMMENDER=content skips LightFM entirely (used by the hosted
    demo, where the compiled LightFM extension crashes on the host's CPU)."""
    return "content" if os.getenv("MOVIEWISE_RECOMMENDER", "").lower() == "content" else "auto"


def topn_for_user(user_id=1, k=12):
    """Get top recommendations using LightFM when available."""
    if recommender_mode() == "content":
        return content_based_recommendations(user_id, k)
    artifacts = load_artifacts()
    mode = artifacts.get('mode', 'fallback')

    if mode == 'lightfm' and artifacts.get('model') is not None:
        try:
            model = artifacts['model']
            items = artifacts['items']

            if not items:
                return []

            all_users = list(User.objects.values_list('id', flat=True)) or [1]
            if user_id not in all_users:
                return content_based_recommendations(user_id, k)

            user_index = all_users.index(user_id)

            item_indices = np.arange(len(items))

            scores = model.predict(
                user_ids=np.repeat(user_index, len(items)),
                item_ids=item_indices
            )

            ranked_db_ids = [items[i] for i in np.argsort(-scores)]
            chosen_db_ids = _top_unrated(ranked_db_ids, _rated_movie_ids(user_id), k)

            movies = list(Movie.objects.filter(id__in=chosen_db_ids))
            movies.sort(key=lambda m: chosen_db_ids.index(m.id))
            return movies

        except Exception as e:
            logger.exception("LightFM prediction failed, using content-based fallback: %s", e)
            return content_based_recommendations(user_id, k)

    elif mode == 'fallback' and artifacts.get('model') is not None:
        try:
            scores = artifacts['model']
            items = artifacts['items']
            if not items:
                return []
            sorted_items = sorted(items, key=lambda i: scores.get(i, 0), reverse=True)
            chosen = _top_unrated(sorted_items, _rated_movie_ids(user_id), k)
            movies = list(Movie.objects.filter(id__in=chosen))
            movies.sort(key=lambda m: chosen.index(m.id))
            return movies
        except Exception as e:
            logger.exception("Fallback prediction failed, using content-based mode: %s", e)
            return content_based_recommendations(user_id, k)

    return content_based_recommendations(user_id, k)