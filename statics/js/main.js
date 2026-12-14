// ========================================
// Initialize AOS immediately (script at bottom of body)
// ========================================
AOS.init({
  duration: 800,
  easing: 'ease-in-out',
  once: true
});

window.addEventListener('load', function() {
  AOS.refresh();
});

// ========================================
// Main Initialization
// ========================================
document.addEventListener('DOMContentLoaded', function() {
  'use strict';

  initStickyHeader();
  initMobileMenu();
  initCarousels();
  initLightbox();
  initIsotope();
  initCounters();
  initSearchToggle();
  initSmoothScroll();
  initScrollToTop();
  initPriceRangeSlider();
});

// ========================================
// Sticky Header
// ========================================
function initStickyHeader() {
  var header = document.getElementById('sticky-header');
  if (!header) return;

  function handleScroll() {
    var scrollTop = window.pageYOffset || document.documentElement.scrollTop;
    if (scrollTop > 400) {
      header.classList.add('sticky');
    } else {
      header.classList.remove('sticky');
    }
  }

  window.addEventListener('scroll', handleScroll);
  handleScroll();
}

// ========================================
// Mobile Menu (Bootstrap 5 Offcanvas replacement for SlickNav)
// ========================================
function initMobileMenu() {
  var mobileMenuContainer = document.querySelector('.mobile_menu');
  var navigation = document.getElementById('navigation');

  if (!mobileMenuContainer || !navigation) return;

  // Create mobile menu toggle button
  var toggleBtn = document.createElement('button');
  toggleBtn.className = 'mobile-menu-toggle';
  toggleBtn.setAttribute('aria-label', 'Toggle navigation');
  toggleBtn.innerHTML = '<span class="fa-solid fa-bars"></span>';
  mobileMenuContainer.appendChild(toggleBtn);

  // Create mobile nav wrapper
  var mobileNav = document.createElement('div');
  mobileNav.className = 'mobile-nav-wrapper';
  mobileNav.innerHTML = '<div class="mobile-nav-close"><span class="fa-solid fa-xmark"></span></div>';

  // Clone navigation
  var navClone = navigation.cloneNode(true);
  navClone.id = 'mobile-navigation';
  mobileNav.appendChild(navClone);
  mobileMenuContainer.appendChild(mobileNav);

  // Create overlay
  var overlay = document.createElement('div');
  overlay.className = 'mobile-nav-overlay';
  document.body.appendChild(overlay);

  // Toggle menu
  toggleBtn.addEventListener('click', function(e) {
    e.preventDefault();
    document.body.classList.add('mobile-menu-open');
  });

  // Close menu
  var closeBtn = mobileNav.querySelector('.mobile-nav-close');
  closeBtn.addEventListener('click', function() {
    document.body.classList.remove('mobile-menu-open');
  });

  overlay.addEventListener('click', function() {
    document.body.classList.remove('mobile-menu-open');
  });

  // Handle submenu toggles
  var submenuParents = mobileNav.querySelectorAll('li > a + ul.submenu');
  submenuParents.forEach(function(submenu) {
    var parentLi = submenu.parentElement;
    var link = parentLi.querySelector(':scope > a');

    // Create toggle button
    var toggle = document.createElement('span');
    toggle.className = 'submenu-toggle';
    toggle.innerHTML = '+';
    link.appendChild(toggle);

    toggle.addEventListener('click', function(e) {
      e.preventDefault();
      e.stopPropagation();
      parentLi.classList.toggle('submenu-open');
      toggle.innerHTML = parentLi.classList.contains('submenu-open') ? '-' : '+';
    });
  });

  // Close on link click
  mobileNav.querySelectorAll('a').forEach(function(link) {
    link.addEventListener('click', function(e) {
      if (!link.querySelector('.submenu-toggle')) {
        document.body.classList.remove('mobile-menu-open');
      }
    });
  });
}

// ========================================
// Carousels (Swiper)
// ========================================
function initCarousels() {
  // Helper to wrap slides in swiper-wrapper
  function wrapSwiperSlides(container) {
    if (!container || container.querySelector('.swiper-wrapper')) return;

    var children = Array.from(container.children);
    var wrapper = document.createElement('div');
    wrapper.className = 'swiper-wrapper';

    children.forEach(function(child) {
      child.classList.add('swiper-slide');
      wrapper.appendChild(child);
    });

    container.appendChild(wrapper);
  }

  // Hero Slider
  var heroSlider = document.querySelector('.slider_active');
  if (heroSlider) {
    wrapSwiperSlides(heroSlider);
    heroSlider.classList.add('swiper');

    // Add navigation buttons
    var prevBtn = document.createElement('div');
    prevBtn.className = 'swiper-button-prev';
    prevBtn.innerHTML = '<i class="fa-solid fa-angle-left"></i>';
    heroSlider.appendChild(prevBtn);

    var nextBtn = document.createElement('div');
    nextBtn.className = 'swiper-button-next';
    nextBtn.innerHTML = '<i class="fa-solid fa-angle-right"></i>';
    heroSlider.appendChild(nextBtn);

    new Swiper('.slider_active', {
      slidesPerView: 1,
      loop: true,
      autoplay: {
        delay: 5000,
        disableOnInteraction: false
      },
      effect: 'fade',
      fadeEffect: {
        crossFade: true
      },
      speed: 800,
      navigation: {
        nextEl: '.slider_active .swiper-button-next',
        prevEl: '.slider_active .swiper-button-prev'
      }
    });
  }

  // Testimonials Carousel
  var testimonialSlider = document.querySelector('.testmonial_active');
  if (testimonialSlider) {
    wrapSwiperSlides(testimonialSlider);
    testimonialSlider.classList.add('swiper');

    // Add pagination
    var pagination = document.createElement('div');
    pagination.className = 'swiper-pagination';
    testimonialSlider.appendChild(pagination);

    var testimonialSlides = testimonialSlider.querySelectorAll('.swiper-slide').length;

    new Swiper('.testmonial_active', {
      slidesPerView: 1,
      // Swiper cannot loop fewer than three slides; one quote just sits there
      loop: testimonialSlides > 2,
      // with only two quotes autoplay has to wrap back to the first one
      rewind: testimonialSlides <= 2,
      autoplay: testimonialSlides > 1 ? {
        delay: 5000,
        disableOnInteraction: false
      } : false,
      speed: 800,
      pagination: {
        el: '.testmonial_active .swiper-pagination',
        clickable: true
      }
    });
  }

  // Brand Carousel
  var brandSlider = document.querySelector('.brand-active');
  if (brandSlider) {
    wrapSwiperSlides(brandSlider);
    brandSlider.classList.add('swiper');

    new Swiper('.brand-active', {
      slidesPerView: 1,
      spaceBetween: 30,
      loop: true,
      autoplay: {
        delay: 3000,
        disableOnInteraction: false
      },
      breakpoints: {
        767: {
          slidesPerView: 4
        },
        992: {
          slidesPerView: 7
        }
      }
    });
  }

  // Project Carousel
  var projectSlider = document.querySelector('.project-active');
  if (projectSlider) {
    wrapSwiperSlides(projectSlider);
    projectSlider.classList.add('swiper');

    // Add navigation buttons
    var projPrevBtn = document.createElement('div');
    projPrevBtn.className = 'swiper-button-prev';
    projPrevBtn.innerHTML = '<i class="fa-solid fa-chevron-left"></i>';
    projectSlider.appendChild(projPrevBtn);

    var projNextBtn = document.createElement('div');
    projNextBtn.className = 'swiper-button-next';
    projNextBtn.innerHTML = '<i class="fa-solid fa-chevron-right"></i>';
    projectSlider.appendChild(projNextBtn);

    new Swiper('.project-active', {
      slidesPerView: 1,
      spaceBetween: 30,
      loop: true,
      navigation: {
        nextEl: '.project-active .swiper-button-next',
        prevEl: '.project-active .swiper-button-prev'
      },
      breakpoints: {
        767: {
          slidesPerView: 1
        },
        1200: {
          slidesPerView: 1
        },
        1501: {
          slidesPerView: 2
        }
      }
    });
  }

  // Details Carousel
  var detailsSlider = document.querySelector('.details_active');
  if (detailsSlider) {
    wrapSwiperSlides(detailsSlider);
    detailsSlider.classList.add('swiper');

    // Add navigation buttons
    var detPrevBtn = document.createElement('div');
    detPrevBtn.className = 'swiper-button-prev';
    detPrevBtn.innerHTML = '<i class="fa-solid fa-angle-left"></i>';
    detailsSlider.appendChild(detPrevBtn);

    var detNextBtn = document.createElement('div');
    detNextBtn.className = 'swiper-button-next';
    detNextBtn.innerHTML = '<i class="fa-solid fa-angle-right"></i>';
    detailsSlider.appendChild(detNextBtn);

    new Swiper('.details_active', {
      slidesPerView: 1,
      loop: true,
      navigation: {
        nextEl: '.details_active .swiper-button-next',
        prevEl: '.details_active .swiper-button-prev'
      }
    });
  }
}

// ========================================
// Lightbox (GLightbox)
// ========================================
function initLightbox() {
  if (typeof GLightbox === 'undefined') return;

  // Convert old Magnific Popup classes to GLightbox
  document.querySelectorAll('.popup-image, .img-pop-up').forEach(function(el) {
    el.classList.add('glightbox');
    el.setAttribute('data-gallery', 'gallery1');
  });

  document.querySelectorAll('.popup-video').forEach(function(el) {
    el.classList.add('glightbox');
  });

  // Initialize GLightbox
  GLightbox({
    selector: '.glightbox',
    touchNavigation: true,
    loop: true
  });
}

// ========================================
// Isotope Filter
// ========================================
function initIsotope() {
  var grid = document.querySelector('.grid');
  if (!grid || typeof Isotope === 'undefined') return;

  // Wait for images to load
  if (typeof imagesLoaded !== 'undefined') {
    imagesLoaded(grid, function() {
      var iso = new Isotope(grid, {
        itemSelector: '.grid-item',
        percentPosition: true,
        masonry: {
          columnWidth: 1
        }
      });

      // Filter buttons
      var filterBtns = document.querySelector('.portfolio-menu');
      if (filterBtns) {
        filterBtns.addEventListener('click', function(e) {
          if (e.target.tagName === 'BUTTON') {
            var filterValue = e.target.getAttribute('data-filter');
            iso.arrange({ filter: filterValue });

            // Update active class
            filterBtns.querySelectorAll('button').forEach(function(btn) {
              btn.classList.remove('active');
            });
            e.target.classList.add('active');
          }
        });
      }
    });
  } else {
    var iso = new Isotope(grid, {
      itemSelector: '.grid-item',
      percentPosition: true
    });
  }
}

// ========================================
// Counter Animation
// ========================================
function initCounters() {
  var counters = document.querySelectorAll('.counter');
  if (!counters.length) return;

  var animated = new Set();

  function animateCounter(el) {
    if (animated.has(el)) return;
    animated.add(el);

    var target = parseInt(el.textContent, 10);
    var duration = 2000;
    var start = 0;
    var startTime = null;

    function step(timestamp) {
      if (!startTime) startTime = timestamp;
      var progress = Math.min((timestamp - startTime) / duration, 1);
      el.textContent = Math.floor(progress * target);
      if (progress < 1) {
        requestAnimationFrame(step);
      } else {
        el.textContent = target;
      }
    }

    requestAnimationFrame(step);
  }

  // Use IntersectionObserver for scroll detection
  if ('IntersectionObserver' in window) {
    var observer = new IntersectionObserver(function(entries) {
      entries.forEach(function(entry) {
        if (entry.isIntersecting) {
          animateCounter(entry.target);
        }
      });
    }, { threshold: 0.5 });

    counters.forEach(function(counter) {
      observer.observe(counter);
    });
  } else {
    // Fallback: animate immediately
    counters.forEach(animateCounter);
  }
}

// ========================================
// Search Toggle
// ========================================
function initSearchToggle() {
  var searchBox = document.getElementById('search_input_box');
  var searchBtn = document.getElementById('search');
  var searchBtn1 = document.getElementById('search_1');
  var closeSearch = document.getElementById('close_search');

  if (searchBox) {
    searchBox.style.display = 'none';
  }

  function toggleSearch() {
    if (searchBox) {
      if (searchBox.style.display === 'none') {
        searchBox.style.display = 'block';
        var input = searchBox.querySelector('input');
        if (input) input.focus();
      } else {
        searchBox.style.display = 'none';
      }
    }
  }

  if (searchBtn) {
    searchBtn.addEventListener('click', function(e) {
      e.preventDefault();
      toggleSearch();
    });
  }

  if (searchBtn1) {
    searchBtn1.addEventListener('click', function(e) {
      e.preventDefault();
      toggleSearch();
    });
  }

  if (closeSearch) {
    closeSearch.addEventListener('click', function(e) {
      e.preventDefault();
      if (searchBox) searchBox.style.display = 'none';
    });
  }
}

// ========================================
// Smooth Scroll
// ========================================
function initSmoothScroll() {
  document.querySelectorAll('a[href^="#"]').forEach(function(anchor) {
    anchor.addEventListener('click', function(e) {
      var href = this.getAttribute('href');
      if (href === '#') return;

      var target = document.querySelector(href);
      if (target) {
        e.preventDefault();
        target.scrollIntoView({
          behavior: 'smooth',
          block: 'start'
        });
      }
    });
  });
}

// ========================================
// Scroll to Top
// ========================================
function initScrollToTop() {
  // Create scroll to top button
  var scrollBtn = document.createElement('div');
  scrollBtn.id = 'scrollUp';
  scrollBtn.innerHTML = '<i class="fa-solid fa-angles-up"></i>';
  scrollBtn.style.display = 'none';
  document.body.appendChild(scrollBtn);

  function toggleScrollBtn() {
    if (window.pageYOffset > 500) {
      scrollBtn.style.display = 'block';
    } else {
      scrollBtn.style.display = 'none';
    }
  }

  window.addEventListener('scroll', toggleScrollBtn);

  scrollBtn.addEventListener('click', function() {
    window.scrollTo({
      top: 0,
      behavior: 'smooth'
    });
  });
}

// ========================================
// Price Range Slider
// ========================================
function initPriceRangeSlider() {
  var sliderContainer = document.getElementById('slider-range');
  var amountInput = document.getElementById('amount');

  if (!sliderContainer) return;

  var minPrice = 0;
  var maxPrice = 3000;
  var minVal = 500;
  var maxVal = 2500;

  // Create slider HTML
  sliderContainer.innerHTML = [
    '<div class="range-slider">',
    '  <div class="range-track"></div>',
    '  <div class="range-selected"></div>',
    '  <input type="range" class="range-input range-min" min="' + minPrice + '" max="' + maxPrice + '" value="' + minVal + '">',
    '  <input type="range" class="range-input range-max" min="' + minPrice + '" max="' + maxPrice + '" value="' + maxVal + '">',
    '</div>'
  ].join('');

  var rangeMin = sliderContainer.querySelector('.range-min');
  var rangeMax = sliderContainer.querySelector('.range-max');
  var rangeSelected = sliderContainer.querySelector('.range-selected');

  function updateSlider() {
    var min = parseInt(rangeMin.value);
    var max = parseInt(rangeMax.value);

    // Prevent crossover
    if (min > max) {
      var temp = min;
      min = max;
      max = temp;
      rangeMin.value = min;
      rangeMax.value = max;
    }

    // Update selected range visual
    var percentMin = ((min - minPrice) / (maxPrice - minPrice)) * 100;
    var percentMax = ((max - minPrice) / (maxPrice - minPrice)) * 100;
    rangeSelected.style.left = percentMin + '%';
    rangeSelected.style.width = (percentMax - percentMin) + '%';

    // Update amount display
    if (amountInput) {
      amountInput.value = '$' + min + ' - $' + max;
    }
  }

  rangeMin.addEventListener('input', updateSlider);
  rangeMax.addEventListener('input', updateSlider);

  // Initial update
  updateSlider();
}

// ========================================
// Dashboard switches: save as soon as they move
// ========================================
document.addEventListener('change', function (event) {
  var input = event.target.closest('[data-submit-on-change]');
  if (!input) return;
  var form = input.closest('form');
  if (form) form.submit();
});
